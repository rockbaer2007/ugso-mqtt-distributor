import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from distributor.bridge_status import BridgeStatusMonitor, TOPIC
from distributor.controller import Controller
from test_distributor import SETTINGS

IDENT = 'a' * 24


class BridgeStatusTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.identity = {'username': 'ugso_status_test', 'password': 'private-dummy', 'hash': '$7$dummy', 'client_id': 'ugso-status-test'}
        (self.base / 'status.json').write_text(json.dumps(self.identity))
        (self.base / 'status-client').mkdir()
        (self.base / 'status-client' / 'mosquitto_sub').write_text('-u ugso_status_test\n-P private-dummy\n')
        self.monitor = BridgeStatusMonitor(self.base)
        self.monitor.process = Mock()
        self.monitor.process.poll.return_value = None
        self.monitor.values = {IDENT: '1'}
        self.inventory = {'available': True, 'invocation': 'b' * 32,
                          'users': {'ugso_status_test': [{'client_id': 'ugso-status-test'}]}}
        self.targets = {IDENT: {'enabled': True}}

    def snapshot(self):
        with patch.object(self.monitor, 'ensure'):
            return self.monitor.snapshot(SETTINGS, self.inventory, self.targets, True)[IDENT]['connection_status']

    def test_notification_one_and_zero_map_to_confirmed_connection_state(self):
        self.assertEqual(self.snapshot(), 'connected')
        self.monitor.values[IDENT] = '0'
        self.assertEqual(self.snapshot(), 'disconnected')

    def test_no_notification_is_unknown_not_connected(self):
        self.monitor.values = {}
        self.assertEqual(self.snapshot(), 'unknown')

    def test_running_subscriber_without_authenticated_local_session_is_unknown(self):
        self.inventory['users'] = {}
        self.assertEqual(self.snapshot(), 'unknown')

    def test_dead_subscriber_cannot_keep_stale_connected_state(self):
        self.monitor.process.poll.return_value = 1
        self.assertEqual(self.snapshot(), 'unknown')

    def test_unavailable_inventory_is_unknown_and_disabled_stays_disabled(self):
        self.inventory['available'] = False
        self.assertEqual(self.snapshot(), 'unknown')
        self.targets[IDENT]['enabled'] = False
        self.assertEqual(self.snapshot(), 'disabled')

    def test_notification_parser_accepts_only_exact_status_topics_and_values(self):
        self.assertIsNotNone(TOPIC.fullmatch(f'ugso/distributor/bridges/{IDENT}/state 1\n'))
        for line in [f'ugso/distributor/bridges/{IDENT}/state 2\n', 'tele/device/RESULT 1\n',
                     f'ugso/distributor/bridges/{IDENT}/state 1 extra\n']:
            self.assertIsNone(TOPIC.fullmatch(line))

    def test_internal_identity_preserved_hidden_and_added_to_password_file(self):
        manager = Controller(self.base, self.base / 'backups')
        users = {'garage': {'hash': '$7$garage', 'enabled': True}}
        manager.write(SETTINGS, users)
        original = (self.base / 'status.json').read_bytes()
        with patch.object(manager, 'hash_password') as hashing:
            manager.ensure_status_identity()
            manager.write(SETTINGS, users)
        hashing.assert_not_called()
        self.assertEqual(original, (self.base / 'status.json').read_bytes())
        self.assertEqual(manager.users(), users)
        self.assertIn('ugso_status_test:$7$dummy', (self.base / 'passwords').read_text())
        with patch('distributor.controller.run', return_value=''), patch.object(manager.monitor, 'snapshot', return_value={
                'available': True, 'complete': True, 'users': {}, 'invocation': 'c' * 32}):
            data = manager.dispatch({'action': 'state'})
        self.assertNotIn('private-dummy', json.dumps(data))
        self.assertEqual([user['name'] for user in data['users']], ['garage'])

    def test_private_status_credentials_are_backed_up(self):
        import tarfile
        manager = Controller(self.base, self.base / 'backups')
        manager.write(SETTINGS, {})
        filename = manager.backup()
        with tarfile.open(manager.backup_dir / filename) as archive:
            self.assertIn('status.json', archive.getnames())
            self.assertIn('status-client/mosquitto_sub', archive.getnames())

    def test_identity_creation_generates_no_plaintext_for_regular_users(self):
        (self.base / 'status.json').unlink()
        manager = Controller(self.base, self.base / 'backups')
        users = {'garage': {'hash': '$7$unchanged', 'enabled': True}}
        manager.write(SETTINGS, users)
        with patch.object(manager, 'hash_password', return_value='$7$generated'):
            manager.ensure_status_identity()
        manager.write(SETTINGS, users)
        self.assertEqual(manager.users(), users)
        self.assertEqual(json.loads((self.base / 'status.json').read_text())['hash'], '$7$generated')

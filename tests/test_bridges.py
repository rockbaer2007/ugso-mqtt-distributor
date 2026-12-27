import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from distributor.config import bridge, read_settings, render_acl
from distributor.controller import Controller
from test_distributor import SETTINGS

TARGET = {'name': 'Home Assistant', 'host': '192.168.10.197', 'port': 1883, 'username': 'mqtt',
          'enabled': True, 'discovery': True, 'discovery_prefix': 'homeassistant'}


class BridgeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.manager = Controller(root, root / 'backups')
        self.users = {'ha': {'hash': '$7$existing', 'enabled': True}}
        self.manager.write(SETTINGS, self.users)
        self.hashing = patch.object(self.manager, 'hash_password', return_value='$7$internal')
        self.hashing.start()
        self.addCleanup(self.hashing.stop)
        self.restart = patch.object(self.manager, 'restart_broker')
        self.restart.start()
        self.addCleanup(self.restart.stop)

    def save(self, target=None, ident='', password='remote-secret'):
        self.manager.dispatch({'action': 'bridge_save', 'id': ident, 'bridge': target or TARGET, 'password': password})
        return next(reversed(self.manager.bridges())) if not ident else ident

    def test_four_independent_outgoing_targets(self):
        ids = []
        for number in range(1, 5):
            ids.append(self.save(dict(TARGET, name=f'Target {number}', host=f'192.168.10.{100+number}', discovery=number != 2), password=f'pass-{number}'))
        self.assertEqual(len(set(ids)), 4)
        config = (self.manager.base / 'mosquitto.conf').read_text()
        self.assertEqual(config.count('connection ugso_'), 4)
        self.assertEqual(config.count('topic # both 1'), 4)
        for number in range(1, 5):
            self.assertIn(f'remote_password pass-{number}', config)
        self.assertEqual(self.manager.users(), self.users)

    def test_discovery_acl_is_per_target_and_normal_users_keep_full_rights(self):
        first = self.save()
        second = self.save(dict(TARGET, host='192.168.10.179', name='ioBroker', discovery=False))
        acl = (self.manager.base / 'acl').read_text()
        parts = acl.split('user ')
        for ident, deny in [(first, False), (second, True)]:
            section = next(p for p in parts if p.startswith('ugso_bridge_' + ident + '\n'))
            self.assertEqual('topic deny homeassistant/#' in section, deny)
            self.assertIn('topic readwrite #', section)
        self.assertIn('user ha\ntopic readwrite #\ntopic read $SYS/#', acl)

    def test_blank_password_preserves_remote_and_local_credentials(self):
        ident = self.save()
        old = self.manager.bridges()[ident]
        self.save(dict(TARGET, name='Changed', discovery=False), ident, '')
        new = self.manager.bridges()[ident]
        for field in ('password', 'local_password', 'local_hash'):
            self.assertEqual(new[field], old[field])

    def test_credentials_not_in_state(self):
        self.save()
        with patch('distributor.controller.run', return_value=''):
            state = self.manager.dispatch({'action': 'state'})
        text = json.dumps(state)
        self.assertNotIn('remote-secret', text)
        self.assertNotIn('local_password', text)
        self.assertNotIn('$7$', text)
        self.assertTrue(state['bridges'][0]['password_set'])

    def test_changed_endpoint_requires_password(self):
        ident = self.save()
        for changes in [{'host': '192.168.10.179'}, {'port': 1884}, {'username': 'new'}]:
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.save(dict(TARGET, **changes), ident, '')

    def test_own_broker_and_duplicate_target_rejected(self):
        with self.assertRaises(ValueError):
            self.save(dict(TARGET, host=SETTINGS['bind'], port=SETTINGS['mqtt_port']))
        self.save()
        with self.assertRaises(ValueError):
            self.save()
        self.assertEqual(len(self.manager.bridges()), 1)

    def test_disable_and_delete_preserve_users(self):
        ident = self.save()
        self.save(dict(TARGET, enabled=False), ident, '')
        self.assertNotIn('connection ugso_', (self.manager.base / 'mosquitto.conf').read_text())
        self.assertNotIn('ugso_bridge_', (self.manager.base / 'passwords').read_text())
        self.manager.dispatch({'action': 'bridge_delete', 'id': ident})
        self.assertEqual(self.manager.bridges(), {})
        self.assertEqual(self.manager.users(), self.users)

    def test_user_change_preserves_target_and_ids(self):
        ident = self.save()
        old = self.manager.bridges()
        self.manager.dispatch({'action': 'user_save', 'name': 'ha', 'enabled': False, 'password': ''})
        self.assertEqual(self.manager.bridges(), old)
        self.assertIn('remote_clientid ugso-' + ident, (self.manager.base / 'mosquitto.conf').read_text())

    def test_failed_restart_restores_all_bridge_files(self):
        ident = self.save()
        before = {p.name: p.read_bytes() for p in self.manager.base.iterdir() if p.is_file()}
        with patch.object(self.manager, 'restart_broker', side_effect=[RuntimeError(), None]):
            with self.assertRaises(RuntimeError):
                self.save(dict(TARGET, discovery=False), ident, '')
        self.assertEqual({name: (self.manager.base / name).read_bytes() for name in before}, before)

    def test_private_targets_and_no_configuration_injection(self):
        for changes in [{'host': 'example.org'}, {'host': '8.8.8.8'}, {'host': '127.0.0.1'},
                        {'port': True}, {'port': 65536}, {'username': 'a\nconnection evil'},
                        {'discovery_prefix': '#'}, {'discovery_prefix': 'homeassistant/+'},
                        {'discovery_prefix': 'homeassistant\ntopic # both 1'}]:
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                bridge(dict(TARGET, **changes))
        for secret in ['hello\nconnection evil', ' secret', 'secret ', '\x00']:
            with self.subTest(secret=secret), self.assertRaises(ValueError):
                self.save(password=secret)

    def test_missing_password_or_unknown_id_changes_nothing(self):
        for ident, secret in [('', ''), ('a' * 24, 'remote-secret'), ('../../other', 'remote-secret')]:
            with self.subTest(ident=ident), self.assertRaises(ValueError):
                self.save(ident=ident, password=secret)
        self.assertEqual(self.manager.bridges(), {})

    def test_legacy_config_upgrade_preserves_users(self):
        (self.manager.base / 'bridges.json').unlink()
        (self.manager.base / 'acl').unlink()
        self.manager.write(read_settings(self.manager.base), self.manager.users(), self.manager.bridges())
        self.assertEqual(self.manager.users(), self.users)
        self.assertEqual(self.manager.bridges(), {})
        self.assertIn('topic readwrite #', (self.manager.base / 'acl').read_text())

    def test_custom_discovery_prefix(self):
        self.save(dict(TARGET, discovery=False, discovery_prefix='my/ha'))
        self.assertIn('topic deny my/ha/#', (self.manager.base / 'acl').read_text())


if __name__ == '__main__':
    unittest.main()

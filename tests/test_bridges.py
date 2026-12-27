import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from distributor.config import bridge, read_settings, overlaps_discovery
from distributor.controller import Controller
from test_distributor import SETTINGS

TARGET = {'name': 'Home Assistant', 'host': '192.168.10.197', 'port': 1883, 'username': 'mqtt',
          'enabled': True, 'discovery': True, 'discovery_prefix': 'homeassistant',
          'protocol': 'mqttv311', 'topics': ['zigbee2mqtt/#']}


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
        for name in ('restart_target', 'stop_target', 'reload_broker', 'revoke_users'):
            fixture = patch.object(self.manager, name)
            fixture.start()
            self.addCleanup(fixture.stop)

    def save(self, target=None, ident='', password='remote-secret'):
        self.manager.dispatch({'action': 'bridge_save', 'id': ident, 'bridge': target or TARGET, 'password': password})
        return next(reversed(self.manager.bridges())) if not ident else ident

    def test_four_independent_outgoing_targets(self):
        ids = []
        for number in range(1, 5):
            ids.append(self.save(dict(TARGET, name=f'Target {number}', host=f'192.168.10.{100+number}', discovery=number != 2), password=f'pass-{number}'))
        self.assertEqual(len(set(ids)), 4)
        config = (self.manager.base / 'mosquitto.conf').read_text()
        self.assertNotIn('connection ugso_', config)
        self.assertNotIn('pass-', config)
        for number, ident in enumerate(ids, 1):
            target = json.loads((self.manager.base / 'targets' / (ident + '.json')).read_text())
            self.assertEqual(target['password'], f'pass-{number}')
            self.assertEqual(target['topics'], ['zigbee2mqtt/#'])
        self.assertEqual(self.manager.users(), self.users)

    def test_discovery_topics_are_per_target_and_normal_users_keep_full_rights(self):
        first = self.save()
        second = self.save(dict(TARGET, host='192.168.10.179', name='ioBroker', discovery=False))
        config = (self.manager.base / 'mosquitto.conf').read_text()
        for ident, discovery in [(first, True), (second, False)]:
            target = json.loads((self.manager.base / 'targets' / (ident + '.json')).read_text())
            self.assertEqual(target['discovery'], discovery)
            self.assertEqual(target['topics'], ['zigbee2mqtt/#'])
        self.assertNotIn('acl_file', config)

    def test_blank_password_preserves_remote_credentials(self):
        ident = self.save()
        old = self.manager.bridges()[ident]
        self.save(dict(TARGET, name='Changed', discovery=False), ident, '')
        new = self.manager.bridges()[ident]
        self.assertEqual(new['password'], old['password'])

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
        self.assertTrue((self.manager.base / 'targets' / (ident + '.json')).exists())

    def test_failed_restart_restores_all_bridge_files(self):
        ident = self.save()
        before = {p.name: p.read_bytes() for p in self.manager.base.iterdir() if p.is_file()}
        with patch.object(self.manager, 'restart_target', side_effect=[RuntimeError(), None]):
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
        self.manager.write(read_settings(self.manager.base), self.manager.users(), self.manager.bridges())
        self.assertEqual(self.manager.users(), self.users)
        self.assertEqual(self.manager.bridges(), {})
        self.assertNotIn('acl_file', (self.manager.base / 'mosquitto.conf').read_text())

    def test_custom_discovery_prefix(self):
        self.save(dict(TARGET, discovery=False, discovery_prefix='my/ha'))
        self.assertNotIn('topic my/ha/#', (self.manager.base / 'mosquitto.conf').read_text())

    def test_global_wildcard_requires_discovery_enabled(self):
        with self.assertRaises(ValueError):
            self.save(dict(TARGET, discovery=False, topics=['#']))
        self.save(dict(TARGET, topics=['#', 'zigbee2mqtt/#']))
        config = (self.manager.base / 'mosquitto.conf').read_text()
        self.assertNotIn('connection ugso_', config)
        self.assertIn('#', next(iter(self.manager.bridges().values()))['topics'])

    def test_discovery_intersection_checks_nested_prefixes_and_wildcards(self):
        for topic in ['#', '+/#', 'homeassistant/#', 'homeassistant', 'homeassistant/+/config']:
            self.assertTrue(overlaps_discovery(topic, 'homeassistant'), topic)
        for topic in ['tele/#', 'homeassistant_other/#', 'zigbee2mqtt/+/set']:
            self.assertFalse(overlaps_discovery(topic, 'homeassistant'), topic)
        self.assertTrue(overlaps_discovery('custom/+/#', 'custom/ha'))
        self.assertFalse(overlaps_discovery('custom', 'custom/ha'))
        self.assertFalse(overlaps_discovery('custom/other/#', 'custom/ha'))

    def test_mqtt5_rendering(self):
        self.save(dict(TARGET, protocol='mqttv50'))
        self.assertEqual(next(iter(self.manager.bridges().values()))['protocol'], 'mqttv50')


if __name__ == '__main__':
    unittest.main()

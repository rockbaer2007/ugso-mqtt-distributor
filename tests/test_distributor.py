import json
import tempfile
import tarfile
import unittest
from pathlib import Path
from unittest.mock import patch

from distributor.config import password, username, validate, render, read_settings
from distributor.controller import Controller
from distributor.web import create_app

SETTINGS = {'name': 'Test MQTT', 'bind': '192.168.10.8', 'network': '192.168.10.0/24', 'mqtt_port': 1883, 'web_port': 8080}


class ConfigTests(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(validate(SETTINGS), SETTINGS)

    def test_disallow_public_wildcard_loopback_network_mismatch(self):
        for address, network in [('0.0.0.0', '0.0.0.0/0'), ('8.8.8.8', '8.8.8.0/24'),
                                 ('127.0.0.1', '127.0.0.0/8'), ('192.168.10.8', '192.168.11.0/24'),
                                 ('192.168.10.8', '128.0.0.0/1'), ('192.168.10.255', '192.168.10.0/24')]:
            with self.subTest(address=address), self.assertRaises(ValueError):
                validate(dict(SETTINGS, bind=address, network=network))

    def test_port_validation(self):
        for port in [True, '1883', -1, 0, 80, 65536, 1.5, 8080]:
            with self.subTest(port=port), self.assertRaises(ValueError):
                validate(dict(SETTINGS, mqtt_port=port))

    def test_config_injection(self):
        for value in ['test\nallow_anonymous true', '../root', 'a:b', '', None]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                username(value)
        for value in ['short', 'longpassword\nadmin:x', 'longpassword\x00', None]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                password(value)
        self.assertEqual(password('Valid:pass 123'), 'Valid:pass 123')

    def test_broker_full_rights_and_no_anonymous(self):
        config = render(SETTINGS)
        self.assertIn('allow_anonymous false', config)
        self.assertIn('listener 1883 192.168.10.8', config)
        self.assertIn('persistence true', config)
        self.assertNotIn('acl_file', config)
        self.assertNotIn('0.0.0.0', config)


class ControllerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.manager = Controller(root, root / 'backups')
        self.users = {'ha': {'hash': '$7$oldhash', 'enabled': True}}
        self.manager.write(SETTINGS, self.users)

    def test_backup_contains_only_config_and_no_clear_password(self):
        name = self.manager.backup()
        with tarfile.open(self.manager.backup_dir / name) as archive:
            self.assertEqual(set(archive.getnames()), {'settings.json', 'users.json', 'passwords', 'mosquitto.conf', 'bridges.json', 'discovery.json'})

    def test_blank_password_preserves_existing_hash(self):
        with patch.object(self.manager, 'reload_broker'), patch.object(self.manager, 'revoke_users'), patch.object(self.manager, 'hash_password') as hashing:
            self.manager.dispatch({'action': 'user_save', 'name': 'ha', 'enabled': False, 'password': ''})
        hashing.assert_not_called()
        self.assertEqual(self.manager.users()['ha']['hash'], '$7$oldhash')
        self.assertEqual((self.manager.base / 'passwords').read_text(), '')

    def test_restart_failure_rolls_back_settings_and_credentials(self):
        with patch.object(self.manager, 'restart_broker', side_effect=[RuntimeError('test'), None]), \
             patch.object(self.manager, 'port_available'):
            with self.assertRaisesRegex(RuntimeError, 'zurückgenommen'):
                self.manager.apply(dict(SETTINGS, mqtt_port=1884), {'new': {'hash': '$7$new', 'enabled': True}})
        self.assertEqual(read_settings(self.manager.base), SETTINGS)
        self.assertEqual(self.manager.users(), self.users)
        self.assertEqual((self.manager.base / 'passwords').read_text(), 'ha:$7$oldhash\n')
        self.assertEqual(len(list(self.manager.backup_dir.glob('*.tar.gz'))), 1)

    def test_state_does_not_expose_hashes(self):
        with patch('distributor.controller.run', return_value=''):
            data = self.manager.dispatch({'action': 'state'})
        self.assertNotIn('hash', json.dumps(data))
        self.assertEqual(data['users'][0]['name'], 'ha')
        self.assertTrue(data['users'][0]['enabled'])
        self.assertIn('connection_status', data['users'][0])

    def test_occupied_port_changes_nothing(self):
        with patch.object(self.manager, 'port_available', side_effect=OSError()), \
             patch.object(self.manager, 'restart_broker') as restart:
            with self.assertRaises(ValueError):
                self.manager.apply(dict(SETTINGS, mqtt_port=1884), self.users)
        restart.assert_not_called()
        self.assertEqual(read_settings(self.manager.base), SETTINGS)

    def test_network_change_rejected(self):
        with self.assertRaises(ValueError):
            self.manager.dispatch({'action': 'settings', 'settings': dict(SETTINGS, bind='192.168.10.9')})

    def test_hash_utility_gets_no_password_argument_and_temp_is_removed(self):
        seen = []

        def fake_run(args):
            seen.append(args)
            self.assertEqual(Path(args[-1]).read_text(), 'new:Valid:pass 123\n')
            Path(args[-1]).write_text('new:$7$newhash\n')
            return ''

        with patch('distributor.controller.run', side_effect=fake_run):
            self.assertEqual(self.manager.hash_password('new', 'Valid:pass 123'), '$7$newhash')
        self.assertNotIn('Valid:pass 123', str(seen))
        self.assertFalse(list(self.manager.base.glob('.credential-*')))
        self.assertEqual(self.manager.users(), self.users)

    def test_failed_hash_utility_removes_plaintext(self):
        with patch('distributor.controller.run', side_effect=RuntimeError()):
            with self.assertRaises(RuntimeError):
                self.manager.hash_password('new', 'Valid:pass 123')
        self.assertFalse(list(self.manager.base.glob('.credential-*')))

    def test_new_user_needs_password_unknown_action_rejected(self):
        for message in [{'action': 'user_save', 'name': 'new', 'enabled': True}, {'action': 'shell', 'command': 'id'}]:
            with self.assertRaises(ValueError):
                self.manager.dispatch(message)

    def test_user_delete_and_preserve_other_user(self):
        others = {'iobroker': {'hash': '$7$other', 'enabled': True}}
        self.manager.write(SETTINGS, {**self.users, **others})
        with patch.object(self.manager, 'reload_broker'), patch.object(self.manager, 'revoke_users'):
            self.manager.dispatch({'action': 'user_save', 'name': 'ha', 'enabled': True})
            self.manager.dispatch({'action': 'user_delete', 'name': 'ha'})
        self.assertEqual(self.manager.users(), others)
        self.assertEqual((self.manager.base / 'passwords').read_text(), 'iobroker:$7$other\n')

    def test_password_file_owner_is_mosquitto_but_user_registry_stays_root_private(self):
        self.manager.gid, self.manager.uid = 188, 189
        with patch('distributor.config.os.chown', create=True) as ownership:
            self.manager.write(SETTINGS, self.users)
        calls = [call.args[1:] for call in ownership.call_args_list]
        self.assertIn((189, 188), calls)
        self.assertIn((0, 188), calls)
        self.assertEqual((self.manager.base / 'passwords').read_text(), 'ha:$7$oldhash\n')
        self.assertEqual(self.manager.users(), self.users)


class WebTests(unittest.TestCase):
    def setUp(self):
        self.messages = []

        def backend(message):
            self.messages.append(message)
            if message['action'] == 'state':
                return {'settings': SETTINGS, 'users': [], 'active': True}
            return {'message': 'ok'}

        self.app = create_app(SETTINGS, 'test-secret', backend)
        self.app.testing = True
        self.client = self.app.test_client()
        self.host = 'http://192.168.10.8:8080'

    def get(self, peer='192.168.10.20', host=None):
        return self.client.get('/api/state', base_url=host or self.host, environ_base={'REMOTE_ADDR': peer})

    def post(self, token, origin=None, peer='192.168.10.20', extra=None):
        return self.client.post('/api/change', base_url=self.host, environ_base={'REMOTE_ADDR': peer},
                                json={'action': 'backup'}, headers={'Origin': origin or self.host,
                                    'X-CSRF-Token': token, **(extra or {})})

    def test_lan_get_and_protection_headers(self):
        response = self.get()
        self.assertEqual(response.status_code, 200)
        self.assertIn('csrf', response.json)
        self.assertEqual(response.headers['Cache-Control'], 'no-store')
        self.assertIn("frame-ancestors 'none'", response.headers['Content-Security-Policy'])

    def test_external_peer_denied_even_with_forwarded_header(self):
        response = self.client.get('/api/state', base_url=self.host,
                    environ_base={'REMOTE_ADDR': '8.8.8.8'}, headers={'X-Forwarded-For': '192.168.10.20'})
        self.assertEqual(response.status_code, 403)
        self.assertFalse(self.messages)

    def test_dns_rebinding_host_denied(self):
        self.assertEqual(self.get(host='http://attacker.example:8080').status_code, 403)

    def test_csrf_required_and_cross_origin_denied(self):
        token = self.get().json['csrf']
        self.assertEqual(self.post('').status_code, 403)
        self.assertEqual(self.post('bad').status_code, 403)
        self.assertEqual(self.post(token, 'https://attacker.example').status_code, 403)
        self.assertEqual(self.post(token).status_code, 200)

    def test_old_csrf_token_rejected_by_new_client(self):
        token = self.get().json['csrf']
        self.client = self.app.test_client()
        self.assertEqual(self.post(token).status_code, 403)

    def test_unknown_action_does_not_reach_controller(self):
        token = self.get().json['csrf']
        before = len(self.messages)
        response = self.client.post('/api/change', base_url=self.host,
                   environ_base={'REMOTE_ADDR': '192.168.10.20'}, json={'action': 'shell'},
                   headers={'Origin': self.host, 'X-CSRF-Token': token})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(len(self.messages), before)

    def test_index_and_assets(self):
        for path in ['/', '/static/app.js', '/static/app.css']:
            with self.client.get(path, base_url=self.host,
                                 environ_base={'REMOTE_ADDR': '192.168.10.20'}) as response:
                self.assertEqual(response.status_code, 200)

    def test_mqttui_link_uses_local_ip_and_keeps_lan_boundary(self):
        response = self.client.get('/mqttui', base_url=self.host,
                                   environ_base={'REMOTE_ADDR': '192.168.10.20'})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.headers['Location'], 'http://192.168.10.8:8088/')
        self.assertEqual(self.client.get('/mqttui', base_url=self.host,
                         environ_base={'REMOTE_ADDR': '8.8.8.8'}).status_code, 403)

    def test_large_request_rejected(self):
        token = self.get().json['csrf']
        response = self.client.post('/api/change', base_url=self.host,
                   environ_base={'REMOTE_ADDR': '192.168.10.20'},
                   json={'action': 'user_save', 'password': 'a' * 70000},
                   headers={'Origin': self.host, 'X-CSRF-Token': token})
        self.assertEqual(response.status_code, 413)


if __name__ == '__main__':
    unittest.main()

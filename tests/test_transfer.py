import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from distributor.controller import Controller
from distributor.transfer import export_config, import_config
from distributor.web import create_app
from test_distributor import SETTINGS
from test_bridges import TARGET


class TransferTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.manager = Controller(Path(temporary.name), Path(temporary.name) / 'backups')
        self.users = {'iob': {'hash': '$7$existinghash', 'enabled': True, 'source_type': 'iobroker',
                              'topic_prefix': 'ioBroker', 'discovery_enabled': True, 'discovery_prefix': 'homeassistant'}}
        self.manager.write(SETTINGS, self.users)
        with patch.object(self.manager, 'hash_password', return_value='$7$internalhash'):
            self.manager.write(SETTINGS, self.users, {'a' * 24: {**TARGET, 'zigbee_safe': True, 'password': 'remote-secret'}})
        self.manager.discovery.configure(self.users)
        self.manager.discovery.observe('ioBroker/power', b'42')
        self.document = self.manager.dispatch({'action': 'config_export'})

    def preview(self, doc=None):
        return self.manager.dispatch({'action': 'import_preview', 'document': doc or self.document})

    def test_round_trip_preserves_ids_passwords_and_no_connections_restart(self):
        before = self.manager.current_config()
        preview = self.preview()
        self.assertEqual(preview['preview']['discovery'], {'added': 0, 'changed': 0})
        with patch.object(self.manager, 'restart_broker') as broker, patch.object(self.manager, 'reload_broker') as reload, \
             patch.object(self.manager, 'restart_target') as target, patch.object(self.manager, 'revoke_users') as revoke:
            result = self.manager.dispatch({'action': 'config_import', 'document': self.document, 'token': preview['token']})
        for operation in (broker, reload, target, revoke):
            operation.assert_not_called()
        self.assertIn('backup', result)
        self.assertEqual(self.manager.current_config(), before)

    def test_export_excludes_live_measurements_and_internal_status_secret(self):
        value = next(iter(self.document['discovery']['values'].values()))
        self.assertNotIn('last_value', value)
        self.assertNotIn('last_seen', value)
        self.assertNotIn('managed_topics', self.document['discovery'])
        self.assertNotIn('local_password', json.dumps(self.document))
        self.assertIn('remote-secret', json.dumps(self.document))

    def test_preview_has_no_writes_and_changed_user_is_shown(self):
        before = {p.name: p.read_bytes() for p in self.manager.base.glob('*.json')}
        self.document['users']['iob']['enabled'] = False
        preview = self.preview()
        self.assertEqual(preview['preview']['users']['changed'], ['iob'])
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.manager.base.glob('*.json')})

    def test_import_keeps_extra_users_targets_and_network_boundary(self):
        candidate = copy.deepcopy(self.document)
        candidate['users'] = {}
        candidate['bridges'] = {}
        candidate['settings'].update(bind='192.168.10.9', network='192.168.10.0/25')
        merged = import_config(candidate, self.manager.current_config())
        self.assertEqual(merged['users'], self.users)
        self.assertEqual(set(merged['bridges']), {'a' * 24})
        self.assertEqual(merged['settings'], SETTINGS)

    def test_live_values_do_not_invalidate_preview(self):
        preview = self.preview()
        self.manager.discovery.observe('ioBroker/power', b'43')
        with patch.object(self.manager, 'restart_target') as target:
            self.manager.dispatch({'action': 'config_import', 'document': self.document, 'token': preview['token']})
        target.assert_not_called()
        self.assertEqual(next(iter(self.manager.discovery.doc['values'].values()))['last_value'], '43')

    def test_settings_change_or_tampered_import_invalidates_preview(self):
        preview = self.preview()
        for token in ('', 'bad', preview['token']):
            doc = copy.deepcopy(self.document)
            doc['settings']['name'] = 'Changed after preview'
            with self.assertRaisesRegex(ValueError, 'Vorschau'):
                self.manager.dispatch({'action': 'config_import', 'document': doc, 'token': token})

    def test_foreign_installation_cannot_replace_existing_entity_ids(self):
        self.document['discovery']['installation_id'] = 'b' * 24
        with self.assertRaisesRegex(ValueError, 'Installations-ID'):
            self.preview()

    def test_migration_into_empty_installation_preserves_exported_ids(self):
        current = self.manager.current_config()
        current['discovery']['values'] = {}
        current['discovery']['installation_id'] = 'b' * 24
        merged = import_config(self.document, current)
        self.assertEqual(merged['discovery']['installation_id'], self.document['discovery']['installation_id'])
        self.assertEqual(set(merged['discovery']['values']), set(self.document['discovery']['values']))

    def test_rejects_bad_hash_unknown_keys_bad_ids_and_arbitrary_discovery_ownership(self):
        variants = []
        for key, value in [('hash', 'user:bad\nadmin:injected'), ('enabled', 'true'), ('command', 'id')]:
            doc = copy.deepcopy(self.document)
            doc['users']['iob'][key] = value
            variants.append(doc)
        doc = copy.deepcopy(self.document)
        doc['discovery']['managed_topics'] = ['homeassistant/sensor/other/config']
        variants.append(doc)
        doc = copy.deepcopy(self.document)
        next(iter(doc['discovery']['values'].values()))['topic'] = 'other/topic'
        variants.append(doc)
        doc = copy.deepcopy(self.document)
        doc['bridges']['../../etc/passwd'] = doc['bridges'].pop('a' * 24)
        variants.append(doc)
        for doc in variants:
            with self.subTest(index=variants.index(doc)), self.assertRaises(ValueError):
                self.preview(doc)

    def test_import_failure_restores_discovery_and_settings(self):
        before = self.manager.current_config()
        self.document['settings']['mqtt_port'] = 1884
        self.document['discovery']['values'][next(iter(self.document['discovery']['values']))]['settings']['name'] = 'New name'
        preview = self.preview()
        with patch.object(self.manager, 'port_available'), patch.object(self.manager, 'restart_broker', side_effect=[RuntimeError(), None]), \
             patch.object(self.manager, 'restart_target'):
            with self.assertRaises(RuntimeError):
                self.manager.dispatch({'action': 'config_import', 'document': self.document, 'token': preview['token']})
        self.assertEqual(self.manager.current_config(), before)

    def test_export_requires_post_origin_and_csrf_and_download_is_not_cached(self):
        app = create_app(SETTINGS, 'secret', self.manager.dispatch)
        client = app.test_client()
        base = 'http://192.168.10.8:8080'
        args = {'base_url': base, 'environ_base': {'REMOTE_ADDR': '192.168.10.20'}}
        self.assertEqual(client.get('/api/export', **args).status_code, 405)
        self.assertEqual(client.post('/api/export', json={}, **args).status_code, 403)
        with patch('distributor.controller.run', return_value=''):
            token = client.get('/api/state', **args).json['csrf']
        response = client.post('/api/export', json={}, headers={'Origin': base, 'X-CSRF-Token': token}, **args)
        self.assertEqual(response.status_code, 200)
        self.assertIn('attachment', response.headers['Content-Disposition'])
        self.assertEqual(response.headers['Cache-Control'], 'no-store')
        self.assertEqual(response.json, self.document)


if __name__ == '__main__':
    unittest.main()

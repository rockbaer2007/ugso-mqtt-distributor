import json
import tempfile
import unittest
from pathlib import Path

from distributor.discovery import DiscoveryEngine, check_sources, default_spec, scalar_values, validate_source, validate_spec


class Published:
    rc = 0

    def wait_for_publish(self, timeout):
        pass

    def is_published(self):
        return True


class Client:
    def __init__(self):
        self.messages = []

    def publish(self, topic, payload, **options):
        self.messages.append((topic, payload, options))
        return Published()


class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.engine = DiscoveryEngine(Path(self.temp.name))
        self.users = {'test': dict(enabled=True, source_type='iobroker', topic_prefix='ioBroker',
                                   discovery_enabled=True, discovery_prefix='homeassistant')}
        self.engine.configure(self.users)

    def entry(self, payload=b'42'):
        self.engine.observe('ioBroker/Test', payload)
        return next(iter(self.engine.doc['values'].values()))

    def enable(self, entry, **options):
        self.engine.save(entry['id'], dict(entry['settings'], enabled=True, **options))

    def test_explicit_source_prefix_and_nonoverlapping_assignment(self):
        self.assertEqual(validate_source({'source_type': 'iobroker', 'topic_prefix': 'ioBroker/#'})['topic_prefix'], 'ioBroker')
        for prefix in ('', '#', 'homeassistant', 'ugso/x', 'ioBroker/+'):
            with self.subTest(prefix=prefix), self.assertRaises(ValueError):
                validate_source(dict(source_type='iobroker', topic_prefix=prefix))
        with self.assertRaises(ValueError):
            check_sources(dict(self.users, other=dict(self.users['test'], topic_prefix='ioBroker/child')))
        with self.assertRaises(ValueError):
            validate_source(dict(source_type='iobroker', topic_prefix='ioBroker', discovery_prefix='ioBroker/ha'))
        with self.assertRaises(ValueError):
            check_sources(dict(self.users, other=dict(self.users['test'], topic_prefix='other', discovery_prefix='ioBroker/discovery')))
        self.engine.observe('ioBrokerOther/Test', b'1')
        self.engine.observe('homeassistant/status', b'online')
        self.assertEqual(self.engine.doc['values'], {})

    def test_scalar_wrapper_and_nested_fields_ignore_metadata(self):
        self.assertEqual(scalar_values(b'{"val":true,"ack":true,"ts":123}'), [(('val',), True, True)])
        self.assertEqual(scalar_values(b'{"a":{"b":2},"array":[1],"null":null}'), [(('a', 'b'), 2, True)])
        self.assertEqual(scalar_values(b'plain text'), [((), 'plain text', False)])
        self.assertEqual(scalar_values(b'[' * 2000 + b'0' + b']' * 2000), [])
        self.assertLessEqual(len(scalar_values(json.dumps(dict((str(i), i) for i in range(50))).encode())), 32)

    def test_both_opt_in_gates_and_original_topic_preserved(self):
        entry = self.entry()
        self.assertFalse(entry['settings']['enabled'])
        self.assertEqual(self.engine.desired(), {})
        self.enable(entry, unit='W', device_class='power', state_class='measurement')
        topic, payload = self.engine.configuration(entry)
        config = json.loads(payload)
        self.assertEqual(config['state_topic'], 'ioBroker/Test')
        self.assertEqual(config['unit_of_measurement'], 'W')
        self.assertNotIn('command_topic', config)
        self.engine.configure({'test': dict(self.users['test'], discovery_enabled=False)})
        self.assertEqual(self.engine.desired(), {})

    def test_id_survives_reload_and_metadata_change(self):
        entry = self.entry()
        self.enable(entry)
        unique_id = json.loads(self.engine.configuration(entry)[1])['unique_id']
        self.enable(entry, name='Changed')
        other = DiscoveryEngine(self.temp.name)
        other.configure(self.users)
        self.assertEqual(json.loads(other.configuration(other.doc['values'][entry['id']])[1])['unique_id'], unique_id)

    def test_boolean_template_and_explicit_control_without_commands(self):
        entry = self.entry(b'{"val":true,"ack":true}')
        self.enable(entry)
        config = json.loads(self.engine.configuration(entry)[1])
        self.assertEqual(config['payload_on'], 'true')
        self.assertIn('value_json["val"]', config['value_template'])
        with self.assertRaises(ValueError):
            self.enable(entry, component='switch', command_topic='other/device/set')
        self.enable(entry, component='switch', command_topic='ioBroker/Test/set')
        config = json.loads(self.engine.configuration(entry)[1])
        self.assertFalse(config['retain'])
        self.assertEqual(config['command_topic'], 'ioBroker/Test/set')

    def test_only_owned_config_removed_and_no_device_command_published(self):
        entry = self.entry()
        self.enable(entry)
        engine = self.engine
        engine.client, engine.connected = Client(), True
        foreign = 'homeassistant/sensor/another/config'
        engine.doc['managed_topics'].append(foreign)
        engine.reconcile()
        own = engine.client.messages[0][0]
        self.assertTrue(engine.snapshot()['values'][0]['published'])
        self.assertEqual(engine.client.messages[0][2], {'qos': 1, 'retain': True})
        engine.save(entry['id'], dict(entry['settings'], enabled=False))
        engine.reconcile()
        self.assertIn((own, '', {'qos': 1, 'retain': True}), engine.client.messages)
        self.assertFalse(any(message[0] == foreign for message in engine.client.messages))
        self.assertTrue(all(message[0].endswith('/config') for message in engine.client.messages))

    def test_validation_rejects_bad_units_energy_class_and_text_number(self):
        for options in (dict(unit='V', device_class='power'), dict(unit='kWh', device_class='energy', state_class='measurement')):
            with self.assertRaises(ValueError):
                validate_spec(dict(default_spec('Test', 1), **options))
        entry = self.entry(b'hello')
        with self.assertRaises(ValueError):
            self.enable(entry, unit='W')

    def test_catalog_limit_and_unknown_schema_fail_closed(self):
        for i in range(510):
            self.engine.observe('ioBroker/' + str(i), b'1')
        self.assertEqual(len(self.engine.doc['values']), 500)
        self.assertTrue(self.engine.error)
        self.engine.flush()
        path = Path(self.temp.name) / 'discovery.json'
        doc = json.loads(path.read_text())
        doc['schema'] = 999
        path.write_text(json.dumps(doc))
        with self.assertRaises(ValueError):
            DiscoveryEngine(self.temp.name)

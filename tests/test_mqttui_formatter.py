import json
import unittest
from distributor.mqttui_formatter import FormatCache, format_json_payload, assert_ui_preserved


class JsonFormatterTests(unittest.TestCase):
    def test_pretty_display_preserves_values_and_original_string(self):
        raw = '{"name":"Küche","power":12.5,"on":false,"id":12345678901234567890123}'
        formatted = format_json_payload(raw)
        self.assertIn('\n', formatted)
        self.assertIn('Küche', formatted)
        self.assertEqual(json.loads(formatted), json.loads(raw))
        self.assertNotIn('\n', raw)

    def test_non_json_and_excessive_or_invalid_inputs_stay_unformatted(self):
        for value in ('ON', '{broken', 'NaN', 'Infinity', '[1,]', None, {}, ' ' * 65537, '[' * 2000, '"\ud800"'):
            self.assertIsNone(format_json_payload(value))

    def test_json_scalars_and_arrays_are_supported(self):
        for raw in ('null', 'true', '123', '"text"', '[1,{"a":2}]'):
            self.assertEqual(json.loads(format_json_payload(raw)), json.loads(raw))

    def test_cache_is_bounded_and_preserves_raw_message_and_broker_identity(self):
        cache = FormatCache(max_entries=2, max_bytes=1024)
        for index in range(3):
            cache.put(dict(topic='test/value', payload='{}', broker_id=index, timestamp='now',
                           display_payload='{\n}', formatted_by='json_formatter'))
        self.assertEqual(len(cache.items), 2)
        raw = dict(topic='test/value', payload='{}', broker_id=2, timestamp='now')
        result = cache.enrich(raw)
        self.assertEqual(result['payload'], '{}')
        self.assertEqual(result['display_payload'], '{\n}')
        self.assertNotIn('display_payload', raw)
        self.assertNotIn('display_payload', cache.enrich({**raw, 'broker_id': 0}))
        self.assertNotIn('display_payload', cache.enrich({**raw, 'payload': '{"different":1}'}))
        cache.put({**raw, 'display_payload': 'x' * 2000, 'formatted_by': 'json_formatter'})
        self.assertLessEqual(cache.size, 1024)

    def test_existing_ui_ids_and_flags_must_match_only_new_disabled_formatter_allowed(self):
        before = {'plugin_configs': {'12': {'id': 12, 'enabled': 1, 'entry_point': 'existing'}}}
        current = {'plugin_configs': {**before['plugin_configs'], '13': {
            'id': 13, 'enabled': 0, 'entry_point': 'mqttui.plugins.examples.json_formatter'}}}
        assert_ui_preserved(before, current)
        current['plugin_configs']['12'] = {'id': 12, 'enabled': 0, 'entry_point': 'existing'}
        with self.assertRaises(AssertionError):
            assert_ui_preserved(before, current)


if __name__ == '__main__':
    unittest.main()

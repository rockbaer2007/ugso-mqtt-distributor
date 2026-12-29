"""Display-only compatibility for MQTTUI's bundled JSON formatter."""
import json
import sqlite3
from collections import OrderedDict
from pathlib import Path

ENTRY_POINT = 'mqttui.plugins.examples.json_formatter'
MAX_INPUT = 65536
MAX_OUTPUT = 262144


def ui_settings_snapshot(path):
    result = {}
    with sqlite3.connect(Path(path).resolve().as_uri() + '?mode=ro', uri=True) as db:
        db.row_factory = sqlite3.Row
        tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        for table in ('users', 'brokers', 'plugin_configs', 'rules', 'topic_favorites', 'filter_presets'):
            if table not in tables:
                continue
            rows = {}
            for record in db.execute('SELECT * FROM "' + table + '"'):
                row = dict(record)
                if table == 'rules':
                    for volatile in ('last_fired', 'fire_count', 'updated_at'):
                        row.pop(volatile, None)
                rows[str(row['id'])] = row
            result[table] = rows
    return result


def assert_ui_preserved(before, current):
    for table, rows in before.items():
        actual = current.get(table, {})
        assert all(actual.get(key) == row for key, row in rows.items()), 'Existing UI settings or IDs changed: ' + table
        extra = set(actual) - set(rows)
        if table == 'plugin_configs':
            assert all(actual[key]['entry_point'] == ENTRY_POINT and not actual[key]['enabled'] for key in extra), 'Unexpected plugin changes'
        else:
            assert not extra, 'Unexpected UI settings added: ' + table


def format_json_payload(payload):
    """Return pretty JSON or None. Never change or publish the original payload."""
    if not isinstance(payload, str):
        return None
    try:
        if len(payload.encode('utf-8')) > MAX_INPUT:
            return None

        def invalid_constant(value):
            raise ValueError('Non-JSON constant')

        value = json.loads(payload, parse_constant=invalid_constant)
        formatted = json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False)
        return formatted if len(formatted.encode('utf-8')) <= MAX_OUTPUT else None
    except (ValueError, TypeError, RecursionError, UnicodeError):
        return None


def message_key(message):
    timestamp = message.get('timestamp')
    if hasattr(timestamp, 'isoformat'):
        timestamp = timestamp.isoformat()
    return str(message.get('broker_id')), message.get('topic'), timestamp


class FormatCache:
    """Small bounded display cache, distinct from MQTT state and persistence."""
    def __init__(self, max_entries=100, max_bytes=2097152):
        self.items = OrderedDict()
        self.size = 0
        self.max_entries = max_entries
        self.max_bytes = max_bytes

    def put(self, message):
        key = message_key(message)
        size = len(json.dumps(message, ensure_ascii=True).encode('utf-8'))
        old = self.items.pop(key, None)
        if old:
            self.size -= old[1]
        if size <= self.max_bytes:
            self.items[key] = (dict(message), size)
            self.size += size
        while self.items and (len(self.items) > self.max_entries or self.size > self.max_bytes):
            _, (_, removed) = self.items.popitem(last=False)
            self.size -= removed

    def enrich(self, message):
        result = dict(message)
        cached = self.items.get(message_key(message))
        if cached and cached[0].get('payload') == message.get('payload'):
            for name in ('display_payload', 'formatted_by'):
                result[name] = cached[0][name]
        return result


def prepare_runner():
    """Install before app creation so upstream wires this runner only once."""
    import mqttui.plugins.runner as module
    if getattr(module.PluginRunner, '_ugso_display_formatter', False):
        return
    original = module.PluginRunner

    class DisplayFormatterRunner(original):
        _ugso_display_formatter = True

        def call_plugin(self, plugin_config, event_type, data):
            if plugin_config.entry_point == ENTRY_POINT:
                formatted = format_json_payload(data.get('payload')) if event_type == 'on_message' else None
                return [] if formatted is None else [
                    {'type': 'transform', 'result': formatted, 'formatter': 'json_formatter'}]
            return super().call_plugin(plugin_config, event_type, data)

        def on_mqtt_message(self, sender, **kwargs):
            payload = kwargs.get('payload', '')
            actions = self.dispatch_message(kwargs.get('topic', ''), payload if isinstance(payload, str) else str(payload))
            remaining = []
            for action in actions:
                if action.get('type') != 'transform':
                    remaining.append(action)
                    continue
                result = action.get('result')
                if action.get('formatter') != 'json_formatter' or not isinstance(result, str):
                    continue
                # Annotation for the UI, never a publish action or a raw-state mutation.
                message = {name: kwargs.get(name) for name in ('topic', 'payload', 'broker_id', 'broker_name')}
                message['timestamp'] = message_key(kwargs)[2]
                message.update(display_payload=result, formatted_by='json_formatter')
                cache = self.app.extensions.get('ugso_json_formats')
                if cache is not None:
                    cache.put(message)
                    from mqttui.extensions import socketio
                    socketio.emit('mqtt_message_transformed', message)
            if remaining:
                self.dispatch_actions(remaining)

    module.PluginRunner = DisplayFormatterRunner


def install_formatter(app):
    from flask import jsonify, request
    from mqttui.extensions import sa
    from mqttui.plugins.models import PluginConfig

    app.extensions['ugso_json_formats'] = FormatCache()
    with app.app_context():
        # Preserve existing IDs, enabled flags and other plugin registrations.
        if PluginConfig.query.filter_by(entry_point=ENTRY_POINT).first() is None:
            name = 'json_formatter'
            index = 0
            while PluginConfig.query.filter_by(name=name).first() is not None:
                index += 1
                name = 'ugso_json_formatter_' + str(index)
            sa.session.add(PluginConfig(name=name, entry_point=ENTRY_POINT, enabled=False,
                version='0.1.13', description='JSON-Anzeige formatieren; Originalnachricht erhalten; kein MQTT-Publish.'))
            sa.session.commit()

    @app.after_request
    def formatted_messages(response):
        if request.path == '/api/v1/messages' and response.status_code == 200 and response.is_json:
            envelope = response.get_json()
            data = envelope.get('data', envelope)
            if isinstance(data, dict) and isinstance(data.get('messages'), list):
                data['messages'] = [app.extensions['ugso_json_formats'].enrich(message) for message in data['messages']]
                return jsonify(envelope)
        return response

    @app.post('/ugso/api/json-formatter/preview')
    def preview():
        # Pure preview on the actual UI service; no plugin setting or MQTT access.
        if request.content_length is not None and request.content_length > 524288:
            return jsonify(error='Payload too large'), 413
        body = request.get_json(silent=True)
        if not isinstance(body, dict) or not isinstance(body.get('payload'), str):
            return jsonify(error='String payload required'), 400
        formatted = format_json_payload(body['payload'])
        return jsonify(valid=formatted is not None, payload=body['payload'], display_payload=formatted,
                       published=False)

"""Exercise the pinned upstream app with our LAN wrapper, without MQTT networking."""
import importlib.util
import json
import os
import secrets
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

vendor = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(vendor))
runtime_path = Path(__file__).resolve().parents[1] / 'distributor' / 'mqttui_runtime.py'
spec = importlib.util.spec_from_file_location('ugso_runtime_test', runtime_path)
runtime = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runtime)

with tempfile.TemporaryDirectory(prefix='ugso-mqttui-smoke-', ignore_cleanup_errors=True) as directory:
    root = Path(directory)
    config = dict(bind='192.168.10.8', network='192.168.10.0/24', port=8088,
                  mqtt_port=1883, mqtt_user='test-only', mqtt_password=secrets.token_urlsafe(24),
                  secret_key=secrets.token_hex(32), local_password=secrets.token_urlsafe(24))
    path = root / 'config.json'
    path.write_text(json.dumps(config))
    # There must be no connection or publish to any real broker in this check.
    with patch('mqttui.mqtt_client.init_mqtt') as init_mqtt:
        app = runtime.build_app(str(path), str(vendor), str(root))
    assert init_mqtt.call_count == 1
    stored = None
    if '--preview' in sys.argv:
        @app.after_request
        def demo_topics(response):
            from flask import request, jsonify
            if request.path == '/api/v1/topics':
                if '--preview-colors' in sys.argv:
                    return jsonify(status='success', data={'topics': [
                        {'topic': topic, 'count': 1} for topic in [
                            *[f'zigbee2mqtt-demo-{group}/device{device}/state'
                              for group in 'abcd' for device in range(2)],
                            'tele/demo-plug/SENSOR', 'stat/demo-plug/RESULT',
                            '$SYS/broker/messages/stored', 'homeassistant/sensor/demo/config']]})
                return jsonify(status='success', data={'topics': [
                    {'topic': topic, 'count': 1} for topic in [
                        *[f'zigbee2mqtt-demo/device{i}/state' for i in range(1500)],
                        '$SYS/broker/messages/stored', 'homeassistant/sensor/demo/config',
                        'tasmota/discovery/demo/config', 'tele/demo-plug/SENSOR', 'stat/demo-plug/RESULT']]})
            if request.path == '/api/v1/messages':
                if '--preview-formatter' in sys.argv:
                    # The normal cache-enrichment hook supplies display metadata.
                    return jsonify(status='success', data={'messages': [] if stored is None else [stored]})
                return jsonify(status='success', data={'messages': [
                    {'topic': f'demo/device{i}/state', 'payload': json.dumps({'demo': 'line\n' * 50}),
                     'timestamp': '2026-01-01T12:00:00', 'broker_name': 'Synthetic'} for i in range(100)]})
            return response
    client = app.test_client()
    kwargs = dict(base_url='http://192.168.10.8:8088', environ_base={'REMOTE_ADDR': '192.168.10.20'})
    page = client.get('/', **kwargs)
    assert page.status_code == 200, page.status_code
    assert b'MQTT' in page.data and b'login-form' not in page.data
    assert config['mqtt_password'].encode() not in page.data
    assert b'/ugso-static/mqttui-graph.js' in page.data
    assert b'x-init="init()"' not in page.data
    assert page.data.index(b'/static/script.js') < page.data.index(b'/ugso-static/mqttui-graph.js')
    assert b'msg.display_payload ?? msg.payload' in page.data
    assert b'x-text="msg.formatted_by"' in page.data
    for asset in ('mqttui-graph.js', 'mqttui-graph.css', 'mqttui-formatter.js'):
        assert client.get('/ugso-static/' + asset, **kwargs).status_code == 200
    assert client.get('/ugso-static/secrets.json', **kwargs).status_code == 404
    for endpoint in ('/api/v1/topics', '/api/v1/messages', '/api/v1/brokers/', '/api/v1/rules/'):
        response = client.get(endpoint, **kwargs)
        assert response.status_code == 200, (endpoint, response.status_code)
    assert client.get('/', base_url='http://attacker.example:8088',
                      environ_base={'REMOTE_ADDR': '192.168.10.20'}).status_code == 403
    assert client.get('/', base_url='http://192.168.10.8:8088',
                      environ_base={'REMOTE_ADDR': '8.8.8.8'}).status_code == 403
    response = client.post('/api/v1/publish', json={'topic': 'test', 'payload': 'never-sent'}, **kwargs)
    assert response.status_code == 403
    from datetime import datetime
    from mqttui.plugins.models import PluginConfig
    from mqttui.plugins.runner import get_plugin_runner
    from mqttui.extensions import socketio
    from mqttui_formatter import ui_settings_snapshot, assert_ui_preserved
    import mqttui.state as mqtt_state
    ui_before = ui_settings_snapshot(root / 'mqttui_users.db')
    with app.app_context():
        plugin = PluginConfig.query.filter_by(entry_point='mqttui.plugins.examples.json_formatter').one()
        assert plugin.enabled is False
        plugin_id, plugin_name = plugin.id, plugin.name
    headers = {'Origin': 'http://192.168.10.8:8088'}
    raw = '{"power":12.5,"on":false,"name":"Küche"}'
    message = dict(topic='ugso-own-test/json', payload=raw, broker_id=123,
                   broker_name='Isolated test', timestamp=datetime(2026, 1, 1, 12))
    runner = get_plugin_runner()
    with patch('mqttui.mqtt_client.publish') as publish, patch.object(socketio, 'emit') as emit, \
            patch('mqttui.plugins.runner.subprocess.Popen') as spawn:
        runner.on_mqtt_message('own-isolated-test', **message)
        emit.assert_not_called()
        assert client.post(f'/api/v1/plugins/{plugin_name}/enable', headers=headers, **kwargs).status_code == 200
        runner.on_mqtt_message('own-isolated-test', **message)
        event, transformed = emit.call_args.args
        assert event == 'mqtt_message_transformed' and transformed['payload'] == raw
        assert '\n' in transformed['display_payload']
        assert json.loads(transformed['display_payload']) == json.loads(raw)
        stored = {**message, 'timestamp': message['timestamp'].isoformat()}
        mqtt_state.messages.append(stored)
        history = client.get('/api/v1/messages', **kwargs).get_json()['data']['messages']
        row = next(item for item in history if item['topic'] == message['topic'])
        assert row['payload'] == raw and row['formatted_by'] == 'json_formatter'
        assert 'display_payload' not in stored
        emit.reset_mock()
        runner.on_mqtt_message('own-isolated-test', **{**message, 'payload': 'ON'})
        emit.assert_not_called()
        preview = client.post('/ugso/api/json-formatter/preview', json={'payload': raw}, headers=headers, **kwargs)
        assert preview.status_code == 200 and preview.get_json()['published'] is False
        assert preview.get_json()['payload'] == raw
        assert client.post('/ugso/api/json-formatter/preview', json={'payload': raw}, **kwargs).status_code == 403
        assert client.post(f'/api/v1/plugins/{plugin_name}/disable', headers=headers, **kwargs).status_code == 200
        with app.app_context():
            plugin = PluginConfig.query.filter_by(id=plugin_id).one()
            assert plugin.name == plugin_name and plugin.enabled is False
        publish.assert_not_called()
        spawn.assert_not_called()
        mqtt_state.messages.remove(stored)
    assert_ui_preserved(ui_before, ui_settings_snapshot(root / 'mqttui_users.db'))
    print('JSON formatter: disabled/enabled, transform, raw history, preview and preserved plugin ID OK. Zero MQTT publishes.')
    print('Pinned MQTTUI + LAN wrapper: UI, auto-login, four read APIs and denied cross-origin publish OK. No MQTT connection.')
    if '--preview' in sys.argv:
        # Local UI review with synthetic topics and no MQTT client.
        app.wsgi_app = app.wsgi_app.app
        app.run(host='127.0.0.1', port=4188, debug=False, use_reloader=False)
    from mqttui.extensions import sa
    with app.app_context():
        sa.session.remove()
        sa.engine.dispose()

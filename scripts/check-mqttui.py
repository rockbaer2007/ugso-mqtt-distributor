"""Deployment smoke check with pure formatter preview; no MQTT publish or rule operations."""
import http.cookiejar
import json
import os
import time
import urllib.request
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'distributor'))
from mqttui_formatter import ui_settings_snapshot, assert_ui_preserved

config = json.loads(Path('/etc/ugso-mqttui/config.json').read_text())
root = f"http://{config['bind']}:{config['port']}"
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
for attempt in range(40):
    try:
        with opener.open(root + '/', timeout=5) as response:
            assert response.status == 200 and b'MQTT' in response.read()
        with opener.open(root + '/api/v1/topics', timeout=5) as response:
            assert response.status == 200
            topics = json.load(response)
        with opener.open(root + '/api/v1/brokers/', timeout=5) as response:
            brokers = json.load(response)
        assert brokers.get('status') == 'success', 'MQTTUI-Brokerstatus fehlt'
        assert any(b.get('connected') and b.get('host') == config['bind']
                   for b in brokers['data']['brokers']), 'MQTTUI noch nicht am lokalen Broker angemeldet'
        break
    except (OSError, AssertionError, ValueError):
        if attempt == 39:
            raise
        time.sleep(1)

raw = '{"own_test":true,"power":12.5,"name":"Küche"}'
request = urllib.request.Request(root + '/ugso/api/json-formatter/preview',
    data=json.dumps({'payload': raw}).encode('utf-8'),
    headers={'Content-Type': 'application/json', 'Origin': root}, method='POST')
with opener.open(request, timeout=5) as response:
    preview = json.load(response)
assert preview['valid'] is True and preview['published'] is False
assert preview['payload'] == raw
assert json.loads(preview['display_payload']) == json.loads(raw)
assert '\n' in preview['display_payload']
print('JSON-Formatter-Vorschau auf dem laufenden Webdienst geprüft; keine MQTT-Veröffentlichung.')

backup = Path(os.environ['UGSO_UI_BACKUP'])
if (backup / 'ui-before.json').exists():
    assert_ui_preserved(json.loads((backup / 'ui-before.json').read_text()),
                        ui_settings_snapshot('/var/lib/ugso-mqttui/mqttui_users.db'))
    print('Vorhandene WebUI-Broker, Benutzer, Regeln, Plugins und IDs erhalten.')
before = json.loads((backup / 'before.json').read_text())
base = Path('/etc/ugso-mqtt-distributor')
for name, previous in before.items():
    current = json.loads((base / name).read_text())
    if name == 'users.json':
        assert all(current.get(key) == value for key, value in previous.items()), 'Bestehender Zugang geändert'
        assert set(current) - set(previous) <= {config['mqtt_user']}
    elif name == 'discovery.json':
        # Live-value caches may advance while the broker stays running.
        assert current.get('installation_id') == previous.get('installation_id')
        for key, entry in previous.get('values', {}).items():
            old_settings = entry.get('settings')
            assert current['values'][key].get('settings') == old_settings, 'Discovery-Zuordnung geändert'
    else:
        assert current == previous, f'{name} verändert'
print('MQTTUI erreichbar; Topics-API lesend geprüft. Bestehende Einstellungen und Ziel-IDs erhalten.')

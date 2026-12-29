"""Read-only deployment smoke check; no publish or rule operations."""
import http.cookiejar
import json
import os
import time
import urllib.request
from pathlib import Path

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

backup = Path(os.environ['UGSO_UI_BACKUP'])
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

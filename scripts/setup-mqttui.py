"""Root-only optional extension configuration; existing identities stay intact."""
import grp
import json
import os
import secrets
import sys
from pathlib import Path

sys.path.insert(0, '/opt/ugso-mqtt-distributor/current')
from distributor.controller import rpc
from distributor.config import atomic

base = Path('/etc/ugso-mqtt-distributor')
settings = json.loads((base / 'settings.json').read_text())
users = json.loads((base / 'users.json').read_text())
path = Path('/etc/ugso-mqttui/config.json')
if path.exists():
    config = json.loads(path.read_text())
    assert config['mqtt_user'] in users and users[config['mqtt_user']]['enabled']
else:
    username = 'ugso_webui_' + secrets.token_hex(8)
    assert username not in users
    config = dict(mqtt_user=username, mqtt_password=secrets.token_urlsafe(32),
                  secret_key=secrets.token_hex(32), local_password=secrets.token_urlsafe(32))
    result = rpc(dict(action='user_save', name=username, password=config['mqtt_password'], enabled=True))
    assert 'error' not in result, 'MQTTUI-Benutzer konnte nicht angelegt werden'
    after = json.loads((base / 'users.json').read_text())
    assert all(after.get(name) == value for name, value in users.items())
config.update(bind=settings['bind'], network=settings['network'], mqtt_port=settings['mqtt_port'], port=8088)
atomic(path, json.dumps(config, indent=2) + '\n', mode=0o640)
os.chown(path, 0, grp.getgrnam('ugso-mqttui').gr_gid)
listener = path.parent / 'listener.env'
atomic(listener, f"UGSO_UI_BIND={settings['bind']}\n", mode=0o640)
os.chown(listener, 0, grp.getgrnam('ugso-mqttui').gr_gid)
print('Eigener MQTTUI-Zugang angelegt/erhalten; bestehende Zugänge unverändert.')

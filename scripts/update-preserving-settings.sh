#!/usr/bin/env bash
# Update the managed installation; no user/device settings are changed by tests.
set -Eeuo pipefail
umask 077
[[ $EUID -eq 0 ]] || { echo 'Bitte mit sudo bash ausführen.' >&2; exit 1; }
source_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
version=$(tr -d '\r\n' < "$source_dir/VERSION")
[[ -f /opt/ugso-mqtt-distributor/.managed ]] || { echo 'Keine verwaltete Installation gefunden.' >&2; exit 1; }
backup_dir="/var/backups/ugso-mqtt-distributor/before-$version-$(date -u +%Y%m%dT%H%M%SZ)-$$"
install -d -m 0700 "$backup_dir"
tar -czf "$backup_dir/config-and-app.tar.gz" -C / etc/ugso-mqtt-distributor opt/ugso-mqtt-distributor
python3 - "$backup_dir/before.json" <<'PY'
import json, os, sys
from pathlib import Path
base = Path('/etc/ugso-mqtt-distributor')
doc = {name: json.loads((base / name).read_text()) for name in ('settings.json', 'users.json', 'bridges.json', 'discovery.json')}
fd = os.open(sys.argv[1], os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
with os.fdopen(fd, 'w') as stream:
    json.dump(doc, stream)
PY
echo "Sicherung: $backup_dir"
bash "$source_dir/install.sh"
cd "$source_dir"
# Only disposable loopback brokers; no installed device topics or commands.
python3 -m unittest discover -s tests -v
python3 - "$backup_dir/before.json" <<'PY'
import json, subprocess, sys, time
from pathlib import Path
from distributor.controller import rpc
before = json.loads(Path(sys.argv[1]).read_text())
base = Path('/etc/ugso-mqtt-distributor')
for name in ('settings.json', 'users.json', 'bridges.json'):
    assert json.loads((base / name).read_text()) == before[name], f'{name}: Einstellungen weichen ab; Sicherung prüfen.'
discovery = json.loads((base / 'discovery.json').read_text())
assert discovery['installation_id'] == before['discovery.json']['installation_id'], 'Discovery-Installations-ID verändert'
for ident, entry in before['discovery.json']['values'].items():
    assert ident in discovery['values'] and discovery['values'][ident]['settings'] == entry['settings'], 'Discovery-Zuordnung verändert'

def invocation(unit):
    return subprocess.check_output(['systemctl', 'show', unit, '--property=InvocationID', '--value'], text=True).strip()

units = ['ugso-mqtt-broker.service'] + [f'ugso-mqtt-target@{ident}.service' for ident, entry in before['bridges.json'].items() if entry['enabled']]
sessions = {unit: invocation(unit) for unit in units}
assert all(sessions.values()), 'Ein Dienst ist nicht aktiv'
document = rpc({'action': 'config_export'})
preview = rpc({'action': 'import_preview', 'document': document})
rpc({'action': 'config_import', 'document': document, 'token': preview['token']})
assert sessions == {unit: invocation(unit) for unit in units}, 'Unveränderter Import hat einen Dienst neu gestartet'
print('Export/Vorschau/Import: IDs und Zugänge erhalten; kein Broker-/Zielneustart beim unveränderten Import.')
for _ in range(12):
    state = rpc({'action': 'state'})
    if all(b['connection_status'] in ('connected', 'disabled') for b in state['bridges']):
        break
    time.sleep(5)
assert state['active'], 'Zentraler Broker nicht aktiv'
connected = sum(b['connection_status'] == 'connected' for b in state['bridges'])
enabled = sum(b['enabled'] for b in state['bridges'])
print(f'MQTT-Ziele verbunden: {connected}/{enabled}. Einstellungen, Benutzer und IDs unverändert.')
if connected != enabled:
    raise SystemExit('Ein Ziel ist nicht verbunden. Zugang/Erreichbarkeit lokal prüfen; keine Geräte geschaltet.')
PY
echo "Update und Prüfungen abgeschlossen. Weboberfläche neu laden; Version $version."

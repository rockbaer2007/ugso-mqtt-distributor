#!/usr/bin/env bash
# Update only the presentation wrapper. Broker and forwarding workers stay running.
set -Eeuo pipefail
umask 077
[[ ${EUID} -eq 0 ]] || { echo 'Bitte mit sudo ausführen.' >&2; exit 1; }
source_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
release=$(readlink -f /opt/ugso-mqttui/current)
[[ -f "$release/runtime/mqttui_runtime.py" && -x "$release/venv/bin/python" && -f /etc/ugso-mqttui/config.json ]] || {
  echo 'Zuerst scripts/install-mqttui.sh ausführen.' >&2; exit 1;
}
stamp=$(date -u +%Y%m%dT%H%M%SZ)-$$
backup="/var/backups/ugso-mqtt-distributor/mqttui-graphics-$stamp"
install -d -m 0700 "$backup"
tar -czf "$backup/config.tar.gz" -C /etc ugso-mqtt-distributor ugso-mqttui
tar -czf "$backup/runtime.tar.gz" -C "$release" runtime
export UGSO_UI_BACKUP="$backup"
python3 - <<'PY'
import json, os, subprocess
from pathlib import Path
base = Path('/etc/ugso-mqtt-distributor')
snapshot = {name: json.loads((base / name).read_text()) for name in
            ('settings.json', 'users.json', 'bridges.json', 'discovery.json') if (base / name).exists()}
backup = Path(os.environ['UGSO_UI_BACKUP'])
(backup / 'before.json').write_text(json.dumps(snapshot))
units = subprocess.check_output(['systemctl', 'list-units', '--type=service', '--no-legend', '--plain',
                                 'ugso-mqtt-broker.service', 'ugso-mqtt-target@*.service'], text=True)
services = [line.split()[0] for line in units.splitlines() if line.strip()]
assert 'ugso-mqtt-broker.service' in services, 'Brokerdienst fehlt'
pids = {service: subprocess.check_output(['systemctl', 'show', service, '-p', 'MainPID', '--value'], text=True).strip()
        for service in services}
assert pids['ugso-mqtt-broker.service'] != '0', 'Broker läuft nicht'
(backup / 'pids.json').write_text(json.dumps(pids))
PY
rollback() {
  trap - ERR
  systemctl stop ugso-mqttui.service || true
  # Restore only files owned by this UI update; live broker settings are untouched.
  tar -xzf "$backup/runtime.tar.gz" -C "$release"
  systemctl start ugso-mqttui.service || true
  echo "Grafikupdate fehlgeschlagen; bisheriger Wrapper wiederhergestellt. Sicherung: $backup" >&2
  exit 1
}
trap rollback ERR
systemctl stop ugso-mqttui.service
tar -czf "$backup/mqttui-data.tar.gz" -C /var/lib ugso-mqttui
python3 - "$source_dir" "$backup" <<'PY'
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(sys.argv[1]) / 'distributor'))
from mqttui_formatter import ui_settings_snapshot
snapshot = ui_settings_snapshot('/var/lib/ugso-mqttui/mqttui_users.db')
Path(sys.argv[2], 'ui-before.json').write_text(json.dumps(snapshot))
PY
install -m 0644 "$source_dir/distributor/mqttui_runtime.py" "$release/runtime/mqttui_runtime.py"
install -m 0644 "$source_dir/distributor/mqttui_formatter.py" "$release/runtime/mqttui_formatter.py"
install -d -m 0755 "$release/runtime/mqttui-assets"
install -m 0644 "$source_dir/distributor/static/"mqttui-graph.* "$release/runtime/mqttui-assets/"
install -m 0644 "$source_dir/distributor/static/mqttui-formatter.js" "$release/runtime/mqttui-assets/"
"$release/venv/bin/python" "$source_dir/scripts/test-mqttui-runtime.py" "$release/vendor"
systemctl start ugso-mqttui.service
python3 "$source_dir/scripts/check-mqttui.py"
python3 - <<'PY'
import json, os, subprocess, urllib.request
from pathlib import Path
backup = Path(os.environ['UGSO_UI_BACKUP'])
for service, pid in json.loads((backup / 'pids.json').read_text()).items():
    current = subprocess.check_output(['systemctl', 'show', service, '-p', 'MainPID', '--value'], text=True).strip()
    assert current == pid, f'{service}: Prozess geändert'
config = json.loads(Path('/etc/ugso-mqttui/config.json').read_text())
root = f"http://{config['bind']}:{config['port']}"
with urllib.request.urlopen(root + '/') as response:
    assert b'/ugso-static/mqttui-graph.js' in response.read()
for asset in ('mqttui-graph.js', 'mqttui-graph.css'):
    with urllib.request.urlopen(root + '/ugso-static/' + asset) as response:
        assert response.status == 200 and len(response.read()) > 100
PY
cat "$source_dir/VERSION" > "$release/runtime/UI_VERSION"
echo "WebUI $(cat "$source_dir/VERSION") installiert. Broker und Zielprozesse unverändert. Sicherung: $backup"
echo 'WebUI auf Port 8088 neu laden und Grafik-Einstellungen öffnen.'

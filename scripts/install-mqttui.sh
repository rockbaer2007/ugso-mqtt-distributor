#!/usr/bin/env bash
# Optional MQTTUI extension. Never restarts the MQTT broker or its target workers.
set -Eeuo pipefail
umask 077
[[ ${EUID} -eq 0 ]] || { echo 'Bitte mit sudo ausführen.' >&2; exit 1; }
source_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
[[ -f /etc/ugso-mqtt-distributor/settings.json && -f /opt/ugso-mqtt-distributor/.managed ]] || {
  echo 'Zuerst den UGSo MQTT Verteiler installieren.' >&2; exit 1;
}
[[ -f "$source_dir/distributor/mqttui_runtime.py" ]] || { echo 'Vollständiges Archiv erforderlich.' >&2; exit 1; }
upstream=ec08e99df1a3081957537bed1aca1e726b3eab51
checksum=30af4d67f13595a3083533d2f0f2e32010637a7a7470cd208a3ca3729ba102b4
stamp=$(date -u +%Y%m%dT%H%M%SZ)-$$
backup="/var/backups/ugso-mqtt-distributor/mqttui-$stamp"
install -d -m 0700 "$backup"
# Config, old application and service files are secured before all changes.
tar -czf "$backup/distributor-config.tar.gz" -C /etc ugso-mqtt-distributor
tar -czf "$backup/distributor-app.tar.gz" -C /opt ugso-mqtt-distributor
if [[ -d /etc/ugso-mqttui ]]; then tar -czf "$backup/mqttui-config.tar.gz" -C /etc ugso-mqttui; fi
if [[ -d /var/lib/ugso-mqttui ]]; then
  systemctl stop ugso-mqttui.service || true
  tar -czf "$backup/mqttui-data.tar.gz" -C /var/lib ugso-mqttui
fi
if [[ -f /etc/systemd/system/ugso-mqttui.service ]]; then
  cp /etc/systemd/system/ugso-mqttui.service "$backup/"
fi
old_ui=$(readlink /opt/ugso-mqttui/current || true)
old_distributor=$(readlink /opt/ugso-mqtt-distributor/current)
broker_pid=$(systemctl show ugso-mqtt-broker -p MainPID --value)
export UGSO_UI_BACKUP="$backup"
python3 - <<'PY'
import json, os, socket
from pathlib import Path
base = Path('/etc/ugso-mqtt-distributor')
settings = json.loads((base / 'settings.json').read_text())
assert settings['mqtt_port'] != 8088 and settings['web_port'] != 8088, 'Port 8088 bereits konfiguriert'
# An existing managed MQTTUI is allowed to be restarted; another listener is not.
if not Path('/etc/systemd/system/ugso-mqttui.service').exists():
    with socket.socket() as sock:
        sock.bind((settings['bind'], 8088))
snapshot = {name: json.loads((base / name).read_text()) for name in
            ('settings.json', 'users.json', 'bridges.json', 'discovery.json') if (base / name).exists()}
Path(os.environ['UGSO_UI_BACKUP'], 'before.json').write_text(json.dumps(snapshot))
PY

rollback() {
  trap - ERR
  systemctl stop ugso-mqttui.service || true
  if [[ -n "$old_ui" ]]; then ln -sfn "$old_ui" /opt/ugso-mqttui/current; fi
  if [[ -f "$backup/mqttui-config.tar.gz" ]]; then tar -xzf "$backup/mqttui-config.tar.gz" -C /etc; fi
  if [[ -f "$backup/mqttui-data.tar.gz" ]]; then tar -xzf "$backup/mqttui-data.tar.gz" -C /var/lib; fi
  if [[ -f "$backup/ugso-mqttui.service" ]]; then
    install -m 0644 "$backup/ugso-mqttui.service" /etc/systemd/system/ugso-mqttui.service
  fi
  ln -sfn "$old_distributor" /opt/ugso-mqtt-distributor/current
  systemctl daemon-reload
  systemctl restart ugso-mqtt-web.service || true
  if [[ -n "$old_ui" ]]; then systemctl start ugso-mqttui.service || true; fi
  echo "Installation fehlgeschlagen; Sicherung: $backup. Broker nicht neu gestartet." >&2
  exit 1
}
trap rollback ERR
apt-get update
DEBIAN_FRONTEND=noninteractive apt-get -o DPkg::Lock::Timeout=300 install --no-upgrade -y python3-venv python3-dev build-essential libffi-dev libssl-dev
id ugso-mqttui >/dev/null 2>&1 || useradd --system --user-group --home-dir /var/lib/ugso-mqttui --shell /usr/sbin/nologin ugso-mqttui
install -d -m 0755 /opt/ugso-mqttui/releases
install -d -m 0750 -o root -g ugso-mqttui /etc/ugso-mqttui
install -d -m 0700 -o ugso-mqttui -g ugso-mqttui /var/lib/ugso-mqttui
release="/opt/ugso-mqttui/releases/$upstream-$stamp"
install -d -m 0755 "$release/vendor" "$release/runtime"
export UGSO_UI_RELEASE="$release" UGSO_UI_REVISION="$upstream" UGSO_UI_CHECKSUM="$checksum"
python3 - <<'PY'
import hashlib, io, os, tarfile, urllib.request
from pathlib import Path
revision = os.environ['UGSO_UI_REVISION']
with urllib.request.urlopen(f'https://codeload.github.com/terdia/mqttui/tar.gz/{revision}', timeout=90) as response:
    data = response.read(32 * 1024 * 1024 + 1)
assert len(data) <= 32 * 1024 * 1024
assert hashlib.sha256(data).hexdigest() == os.environ['UGSO_UI_CHECKSUM'], 'MQTTUI-Prüfsumme falsch'
destination = Path(os.environ['UGSO_UI_RELEASE']) / 'vendor'
with tarfile.open(fileobj=io.BytesIO(data), mode='r:gz') as archive:
    for member in archive.getmembers():
        parts = Path(member.name).parts[1:]
        if not parts:
            continue
        assert not member.issym() and not member.islnk()
        assert all(part not in ('..', '') for part in parts)
        target = destination.joinpath(*parts)
        assert target.resolve().is_relative_to(destination.resolve())
        if member.isdir():
            target.mkdir(parents=True, exist_ok=True)
        elif member.isfile():
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(archive.extractfile(member).read())
        else:
            raise RuntimeError('Nicht unterstützter Archiv-Eintrag')
PY
python3 -m venv "$release/venv"
"$release/venv/bin/python" -m pip install --disable-pip-version-check -r "$release/vendor/requirements.txt"
"$release/venv/bin/python" -m pip check
cp "$source_dir/distributor/mqttui_runtime.py" "$release/runtime/"
cp "$source_dir/distributor/mqttui_formatter.py" "$release/runtime/"
install -d -m 0755 "$release/runtime/mqttui-assets"
cp "$source_dir/distributor/static/"mqttui-graph.* "$release/runtime/mqttui-assets/"
cp "$source_dir/distributor/static/mqttui-formatter.js" "$release/runtime/mqttui-assets/"
chmod -R a+rX "$release"
# Store a separate new MQTT account, preserving all pre-existing users and IDs.
python3 "$source_dir/scripts/setup-mqttui.py"
ln -sfn "$release" /opt/ugso-mqttui/current
install -m 0644 "$source_dir/systemd/ugso-mqttui.service" /etc/systemd/system/ugso-mqttui.service

# Only replace the distributor web program; running controller and targets retain
# their unchanged code and MQTT sessions. The normal installer remains separate.
web_release="/opt/ugso-mqtt-distributor/releases/$(cat "$source_dir/VERSION")-webui-$stamp"
install -d -m 0755 "$web_release"
cp -R "$source_dir/distributor" "$web_release/"
find "$web_release" -type d -exec chmod 0755 {} +
find "$web_release" -type f -exec chmod 0644 {} +
ln -sfn "$web_release" /opt/ugso-mqtt-distributor/current
systemctl daemon-reload
systemctl enable ugso-mqttui.service
systemctl restart ugso-mqtt-web.service ugso-mqttui.service
python3 "$source_dir/scripts/check-mqttui.py"
[[ "$(systemctl show ugso-mqtt-broker -p MainPID --value)" == "$broker_pid" ]] || {
  echo 'Broker-Prozess hat sich während der Installation geändert; bitte prüfen.' >&2; exit 1;
}
trap - ERR
echo "MQTTUI installiert. Sicherung: $backup"
echo 'MQTT-Broker und vorhandene MQTT-Ziele wurden nicht neu gestartet. Keine Gerätebefehle gesendet.'
python3 - <<'PY'
import json
from pathlib import Path
s = json.loads(Path('/etc/ugso-mqttui/config.json').read_text())
print(f"WebUI: http://{s['bind']}:{s['port']}/")
PY

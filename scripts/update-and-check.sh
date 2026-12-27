#!/usr/bin/env bash
set -euo pipefail
[[ $EUID -eq 0 ]] || { echo 'Bitte mit sudo bash starten.' >&2; exit 1; }
source_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
stamp=$(date -u +%Y%m%dT%H%M%SZ)
backup_dir="/var/backups/ugso-mqtt-distributor/before-discovery-$stamp"
install -d -m 0700 "$backup_dir"
tar -czf "$backup_dir/config-and-app.tar.gz" -C / etc/ugso-mqtt-distributor opt/ugso-mqtt-distributor
chmod 0600 "$backup_dir/config-and-app.tar.gz"
python3 - "$backup_dir/before.json" <<'PY'
import json, os, sys
from pathlib import Path
base = Path('/etc/ugso-mqtt-distributor')
doc = {name: json.loads((base/name).read_text()) for name in ('settings.json','users.json','bridges.json')}
fd = os.open(sys.argv[1], os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
with os.fdopen(fd, 'w') as stream:
    json.dump(doc, stream)
PY
echo "Sicherung: $backup_dir"
mapfile -t settings < <(python3 - <<'PY'
import json
from pathlib import Path
s=json.loads(Path('/etc/ugso-mqtt-distributor/settings.json').read_text())
for key in ('bind','network','mqtt_port','web_port'): print(s[key])
PY
)
bash "$source_dir/install.sh" --bind "${settings[0]}" --network "${settings[1]}" --mqtt-port "${settings[2]}" --web-port "${settings[3]}"
cd "$source_dir"
# These tests use disposable loopback brokers and never installed device topics.
python3 -m unittest discover -s tests -v
python3 scripts/verify-installed.py --before "$backup_dir/before.json" "$@"
echo 'Update und Prüfungen abgeschlossen.'

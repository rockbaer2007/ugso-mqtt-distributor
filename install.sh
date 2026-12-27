#!/usr/bin/env bash
# Debian/Raspberry Pi OS with systemd. Run from an extracted release archive.
set -Eeuo pipefail
umask 077
[[ ${EUID} -eq 0 ]] || { echo 'Bitte mit sudo ausführen.' >&2; exit 1; }
command -v apt-get >/dev/null || { echo 'Debian / Raspberry Pi OS erforderlich.' >&2; exit 1; }
[[ -d /run/systemd/system ]] || { echo 'systemd muss laufen.' >&2; exit 1; }
source_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
[[ -f "$source_dir/distributor/controller.py" ]] || { echo 'Archiv zuerst vollständig entpacken.' >&2; exit 1; }
bind='' network='' mqtt_port=1883 web_port=8080
while (($#)); do
  case "$1" in
    --bind|--network|--mqtt-port|--web-port)
      (($# >= 2)) || { echo "Wert fehlt für $1" >&2; exit 1; }
      case "$1" in
        --bind) bind=$2;; --network) network=$2;; --mqtt-port) mqtt_port=$2;; --web-port) web_port=$2;;
      esac
      shift 2;;
    *) echo "Unbekannter Parameter: $1" >&2; exit 1;;
  esac
done
if [[ ! -f /etc/ugso-mqtt-distributor/settings.json && ( -z "$bind" || -z "$network" ) ]]; then
  echo 'Erstinstallation: sudo bash install.sh --bind PI-IP --network LAN-CIDR [--mqtt-port 1883 --web-port 8080]' >&2
  exit 1
fi
for unit in ugso-mqtt-broker ugso-mqtt-controller ugso-mqtt-web ugso-mqtt-target@; do
  if systemctl cat "$unit.service" >/dev/null 2>&1 && [[ ! -f /opt/ugso-mqtt-distributor/.managed ]]; then
    echo "Unbekannter vorhandener Dienst $unit; Installation abgebrochen." >&2; exit 1
  fi
done
install -d -m 0700 /var/backups/ugso-mqtt-distributor
stamp=$(date -u +%Y%m%dT%H%M%SZ)-$$
if [[ -d /etc/ugso-mqtt-distributor ]]; then
  tar -czf "/var/backups/ugso-mqtt-distributor/pre-install-config-$stamp.tar.gz" -C /etc ugso-mqtt-distributor
fi
if [[ -d /opt/ugso-mqtt-distributor ]]; then
  tar -czf "/var/backups/ugso-mqtt-distributor/pre-install-app-$stamp.tar.gz" -C /opt ugso-mqtt-distributor
fi
# Do not let a NEW distribution service seize port 1883. Existing service untouched.
masked_here=0
fresh_mosquitto=0
cleanup() {
  if [[ $masked_here -eq 1 ]]; then systemctl unmask --runtime mosquitto.service >/dev/null 2>&1 || true; fi
}
trap cleanup EXIT
if ! dpkg-query -W -f='${Status}' mosquitto 2>/dev/null | grep -q '^install ok installed$'; then
  if systemctl cat mosquitto.service >/dev/null 2>&1; then
    echo 'Eine manuelle Mosquitto-Installation wurde gefunden. Vor der Paketinstallation bitte separat prüfen.' >&2
    exit 1
  fi
  fresh_mosquitto=1
  if [[ ! -e /run/systemd/system/mosquitto.service && ! -L /run/systemd/system/mosquitto.service ]]; then
    systemctl mask --runtime mosquitto.service
    masked_here=1
  fi
fi
apt-get update
DEBIAN_FRONTEND=noninteractive apt-get -o DPkg::Lock::Timeout=300 install --no-upgrade -y mosquitto mosquitto-clients iproute2 python3 python3-flask python3-waitress python3-paho-mqtt
if [[ $fresh_mosquitto -eq 1 ]]; then
  systemctl disable mosquitto.service >/dev/null 2>&1 || true
fi
cleanup
masked_here=0
if [[ $fresh_mosquitto -eq 1 ]]; then
  systemctl disable mosquitto.service
fi
id ugso-mqtt >/dev/null 2>&1 || useradd --system --user-group --home-dir /var/lib/ugso-mqtt-distributor/web --shell /usr/sbin/nologin ugso-mqtt
install -d -m 0755 /opt/ugso-mqtt-distributor /opt/ugso-mqtt-distributor/releases /var/lib/ugso-mqtt-distributor
install -d -m 0750 -o mosquitto -g mosquitto /var/lib/ugso-mqtt-distributor/broker
install -d -m 0700 -o ugso-mqtt -g ugso-mqtt /var/lib/ugso-mqtt-distributor/web
version=$(tr -d '\r\n' < "$source_dir/VERSION")
[[ "$version" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || { echo 'Ungültige Version.' >&2; exit 1; }
release="/opt/ugso-mqtt-distributor/releases/$version-$stamp"
install -d -m 0755 "$release"
cp -R "$source_dir/distributor" "$release/"
find "$release" -type d -exec chmod 0755 {} +
find "$release" -type f -exec chmod 0644 {} +
cd "$release"
old_release=$(readlink /opt/ugso-mqtt-distributor/current || true)
unit_backup="/var/backups/ugso-mqtt-distributor/units-$stamp"
install -d -m 0700 "$unit_backup"
for unit in ugso-mqtt-broker ugso-mqtt-controller ugso-mqtt-web ugso-mqtt-target@; do
  if [[ -f "/etc/systemd/system/$unit.service" ]]; then
    cp "/etc/systemd/system/$unit.service" "$unit_backup/"
  fi
done
rollback() {
  trap - ERR
  if [[ -n "$old_release" ]]; then
    systemctl stop ugso-mqtt-web.service ugso-mqtt-controller.service 'ugso-mqtt-target@*.service' ugso-mqtt-broker.service || true
    tar -xzf "/var/backups/ugso-mqtt-distributor/pre-install-config-$stamp.tar.gz" -C /etc
    ln -sfn "$old_release" /opt/ugso-mqtt-distributor/current
    for unit in ugso-mqtt-broker ugso-mqtt-controller ugso-mqtt-web ugso-mqtt-target@; do
      if [[ -f "$unit_backup/$unit.service" ]]; then
        install -m 0644 "$unit_backup/$unit.service" "/etc/systemd/system/$unit.service"
      elif [[ "$unit" == 'ugso-mqtt-target@' ]]; then
        rm -f /etc/systemd/system/ugso-mqtt-target@.service
      fi
    done
    systemctl daemon-reload
    systemctl restart ugso-mqtt-broker.service ugso-mqtt-controller.service ugso-mqtt-web.service || true
  fi
  echo 'Installation fehlgeschlagen. Vorhandener Programmstand und Konfiguration wurden zurückgestellt; Dienststatus lokal prüfen. Sicherungen: /var/backups/ugso-mqtt-distributor.' >&2
  exit 1
}
trap rollback ERR
# Stop configuration writers before migrating; broker sessions stay up until the update restart.
if [[ -n "$old_release" ]]; then
  systemctl stop ugso-mqtt-web.service ugso-mqtt-controller.service
fi
python3 -m distributor.setup --bind "$bind" --network "$network" --mqtt-port "$mqtt_port" --web-port "$web_port"
for unit in ugso-mqtt-broker ugso-mqtt-controller ugso-mqtt-web ugso-mqtt-target@; do
  install -m 0644 "$source_dir/systemd/$unit.service" "/etc/systemd/system/$unit.service"
done
ln -sfn "$release" /opt/ugso-mqtt-distributor/current
touch /opt/ugso-mqtt-distributor/.managed
chmod 0644 /opt/ugso-mqtt-distributor/.managed
systemctl daemon-reload
systemctl enable ugso-mqtt-broker.service ugso-mqtt-controller.service ugso-mqtt-web.service
check_services() {
  systemctl restart ugso-mqtt-broker.service ugso-mqtt-controller.service ugso-mqtt-web.service || return 1
  sleep 3
  systemctl is-active --quiet ugso-mqtt-broker.service ugso-mqtt-controller.service ugso-mqtt-web.service || return 1
  python3 -c 'from distributor.controller import rpc; assert rpc({"action":"state"})["active"]' || return 1
}
if ! check_services; then rollback; fi
trap - ERR
echo 'Installiert. Adresse ausschließlich über die feste Pi-IP öffnen:'
python3 -c 'from distributor.config import read_settings; s=read_settings(); print("http://%s:%s/" % (s["bind"], s["web_port"]))'
echo 'Noch kein Standardbenutzer: ersten MQTT-Zugang in der Weboberfläche anlegen.'

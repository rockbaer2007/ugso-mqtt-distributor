#!/usr/bin/env bash
set -Eeuo pipefail
[[ ${EUID} -eq 0 ]] || { echo 'Bitte mit sudo ausführen.' >&2; exit 1; }
[[ -f /opt/ugso-mqtt-distributor/.managed ]] || { echo 'Keine verwaltete Installation gefunden.' >&2; exit 1; }
systemctl stop 'ugso-mqtt-target@*.service'
systemctl disable --now ugso-mqtt-web.service ugso-mqtt-controller.service ugso-mqtt-broker.service
echo 'Nur die UGSo-Dienste einschließlich eigener Zieldienste wurden deaktiviert. Programme, Einstellungen, MQTT-Daten und Sicherungen bleiben erhalten.'
echo 'Andere Mosquitto-Dienste bleiben unverändert.'

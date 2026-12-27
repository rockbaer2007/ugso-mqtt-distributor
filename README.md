# UGSo MQTT Verteiler 0.1.0

Eigenständiger MQTT-Broker mit kompakter Webverwaltung für Raspberry Pi 4 und Linux. Mehrere Zigbee2MQTT-Instanzen, Home Assistant und ioBroker verbinden sich mit demselben Broker. Statusmeldungen und Steuerbefehle laufen in beide Richtungen über ihre jeweiligen MQTT-Topics.

**Vorbereiteter Erststand. Lokal geprüft; Installation und echter Brokerbetrieb auf dem Raspberry Pi sind noch nicht abgenommen.** Bestehende Geräte und HA-Installationen wurden nicht verändert.

## Enthalten

- Mosquitto als Broker für MQTT 3.1.1 / 5; eigene Konfiguration und Persistenz.
- Einstellbarer MQTT-TCP-Port und Web-Port, jeweils 1024–65535.
- Bis zu 100 MQTT-Benutzer mit eigenen Passwörtern, aktivierbar/deaktivierbar und entfernbar.
- Alle aktivierten Benutzer dürfen alle normalen Topics lesen und schreiben; keine Topic-Einschränkung. Brokerinterne `$SYS`-Topics folgen den Mosquitto-Regeln.
- Keine anonyme MQTT-Anmeldung und kein vorgegebenes Standardpasswort.
- Webverwaltung ohne Anmeldung, gebunden an eine feste private IPv4-Adresse und ein freigegebenes internes IPv4-Netz.
- Automatische Konfigurationssicherung vor Änderungen; Rücknahme bei fehlgeschlagenem Broker-Neustart.
- Drei eigene systemd-Dienste, getrennt von einer eventuell vorhandenen Mosquitto-Installation.

## Pi vorbereiten

Empfohlen: Raspberry Pi OS Lite 64 Bit, aktueller Debian-Stand mit systemd, LAN-Verbindung und feste DHCP-Zuordnung für den Pi. Der Installer verwendet die vom Betriebssystem gepflegten Pakete `mosquitto`, `mosquitto-clients`, `python3-flask` und `python3-waitress`. apt benötigt Internetzugriff. Es werden keine Home-Assistant-Zugangsdaten benötigt.

Der Pi braucht eine eigene freie IP-Adresse; die Beispieladresse unten muss durch seine tatsächliche Adresse ersetzt werden. Das Netz muss zur Adresse passen. HTTP wird ausschließlich mit der numerischen IP-Adresse geöffnet; Hostnamen und Reverse-Proxys sind in diesem Erststand nicht vorgesehen.

## Installation

Direkt von GitHub herunterladen:

```bash
wget https://github.com/rockbaer2007/ugso-mqtt-distributor/releases/download/v0.1.0/ugso-mqtt-distributor-0.1.0.tar.gz
wget https://github.com/rockbaer2007/ugso-mqtt-distributor/releases/download/v0.1.0/SHA256SUMS.txt
sha256sum --ignore-missing -c SHA256SUMS.txt
```

Nur bei erfolgreicher Prüfsummenprüfung fortfahren. Alle Downloads sind unter [GitHub Releases](https://github.com/rockbaer2007/ugso-mqtt-distributor/releases) verfügbar, einschließlich ZIP.

Archiv auf den Pi kopieren und dort entpacken. Beispiel mit **fiktiver Pi-Adresse** `192.168.178.50`:

```bash
tar -xzf ugso-mqtt-distributor-0.1.0.tar.gz
cd ugso-mqtt-distributor-0.1.0
sudo bash install.sh --bind 192.168.178.50 --network 192.168.178.0/24 --mqtt-port 1883 --web-port 8080
```

Danach `http://192.168.178.50:8080/` öffnen und zuerst einen MQTT-Benutzer anlegen. Ohne Benutzer lehnt der Broker alle MQTT-Anmeldungen ab. Im Installer werden keine Passwörter eingegeben oder in Befehlsargumenten gespeichert.

Ist ein gewünschter Port schon belegt, bricht die Ersteinrichtung ab. Einen freien Port wählen; ein vorhandener fremder Broker wird nicht angehalten oder umkonfiguriert. Bei einer neu installierten Mosquitto-Paketversion wird der distributionsseitige Standarddienst nicht gestartet, stattdessen nur der eigene UGSo-Dienst. Bereits installierte Pakete werden durch den Installer nicht gezielt aktualisiert (`apt --no-upgrade`).

## Zugriff im internen Netz

Die Weboberfläche hat absichtlich keine Anmeldung. **Jedes Gerät im freigegebenen Netz kann dort Benutzer und Einstellungen ändern.** Die Netzgrenze wird am Pi bei der Einrichtung festgelegt; über die Weboberfläche sind Servername und Ports änderbar.

Der Erststand verwendet HTTP und unverschlüsseltes MQTT-TCP im vertrauenswürdigen LAN. Eine Portänderung auf 8883 schaltet kein TLS ein. Keine Internet-Portweiterleitungen oder öffentliche Proxy-Freigaben einrichten. Passwörter sind auf dem Übertragungsweg im LAN nicht durch TLS geschützt. Bei Zugriff aus anderen Netzen ist eine spätere ausdrücklich konfigurierte VPN-/TLS-Lösung erforderlich.

Der Webdienst prüft die tatsächliche Absender-IP, den HTTP-Host, Origin und Sitzungstoken bei Änderungen. Weiterleitungsheader werden nicht als Berechtigung akzeptiert. Der HTTP-Dienst läuft ohne root-Rechte; nur ein lokaler Unix-Socket-Dienst darf die fest vorgegebenen Brokerdateien und Dienste verwalten.

## Clients verbinden

Für jeden Dienst einen eigenen Benutzer anlegen, beispielsweise `zigbee_garage`, `zigbee_og`, `ha`, `iobroker`. Alle haben dieselben vollen Topic-Rechte. Jeder Client benötigt außerdem eine eigene Client-ID.

In jeder Zigbee2MQTT-Instanz einen **anderen `base_topic`** verwenden, damit Geräte- und Steuerpfade nicht kollidieren, z. B. `zigbee_garage`, `zigbee_og`, `zigbee_keller`, `zigbee_garten`. Brokeradresse, Port und den jeweiligen Benutzer in den Clients eintragen. An der zentralen Verwaltung müssen keine Zielclients oder Weiterleitungsregeln angelegt werden: MQTT-Clients abonnieren ihre Topics selbst.

Home Assistant und ioBroker an denselben Broker anschließen. Das bedeutet noch keine automatische Geräteerstellung: Discovery und die jeweilige Zigbee2MQTT-/MQTT-Integration müssen im Zielsystem passend eingerichtet sein. Bestehende MQTT-Discovery-Einträge oder Gerätezuordnungen werden vom Installer nicht migriert.

## Sicherungen und Updates

- `/etc/ugso-mqtt-distributor/`: Einstellungen, Benutzer-Hashes und Brokerkonfiguration.
- `/var/lib/ugso-mqtt-distributor/broker/`: Mosquitto-Persistenz.
- `/var/lib/ugso-mqtt-distributor/web/`: lokaler Sitzungsschlüssel.
- `/var/backups/ugso-mqtt-distributor/`: rootgeschützte Sicherungen. Keine automatische Löschung.
- `/opt/ugso-mqtt-distributor/releases/`: Programmstände; `current` verweist auf den verwendeten Stand.

Automatische Web-Sicherungen enthalten die vier Konfigurationsdateien, einschließlich Passwort-Hashes, **keine vollständige Datensicherung**. Für ein vollständiges Pi-Backup zusätzlich die Persistenz und den Programmstand sichern, vorzugsweise mit gestopptem Broker oder einem konsistenten Datenträgerabbild. Sicherungsarchive vertraulich behandeln. Mosquitto speichert periodisch und bei geordnetem Beenden; nach Stromausfall können noch nicht gespeicherte Änderungen fehlen.

Für ein Update das neue Archiv separat entpacken und `sudo bash install.sh` ausführen. Bestehende Einstellungen und Passwörter bleiben erhalten; erneut übergebene Erstinstallationsparameter überschreiben sie nicht. Vorhandene App und Konfiguration werden vorher archiviert. Bei fehlgeschlagenem Dienststart wird, soweit vorhanden, der vorherige Programmverweis mit seinen Dienstdateien zurückgestellt. Schlägt auch dies fehl, sind die Sicherungen lokal wiederherzustellen. Unterbrochene Dateisystemschreibvorgänge nach einem Stromausfall erfordern gegebenenfalls ebenfalls manuelle Wiederherstellung.

Port- und Benutzeränderungen starten nur den eigenen Broker neu, damit alte Verbindungen wirklich getrennt werden. Clients müssen automatische Wiederverbindung unterstützen. Beim Ändern des Web-Ports öffnet die Oberfläche nach wenigen Sekunden die neue Adresse.

## Status und Abschalten

```bash
systemctl status ugso-mqtt-broker ugso-mqtt-controller ugso-mqtt-web
journalctl -u ugso-mqtt-broker -u ugso-mqtt-controller -u ugso-mqtt-web --since '-10 min'
sudo bash uninstall.sh
```

`uninstall.sh` deaktiviert ausschließlich die drei UGSo-Dienste. Programme, Einstellungen, MQTT-Persistenz, Benutzer und Sicherungen bleiben erhalten. Andere Mosquitto-Dienste werden nicht verändert.

## Prüfungen

```bash
python3 -m unittest discover -s tests -v
bash -n install.sh
bash -n uninstall.sh
node --check distributor/static/app.js
python3 scripts/package.py
```

Die Python-Tests benötigen Flask. Der zusätzliche echte Broker-Test läuft nur auf Linux mit den vier Mosquitto-Werkzeugen und verwendet ausschließlich Loopback, temporäre Dateien und eigene Testprozesse. Er ändert keine Dienste und keine echten Zugangsdaten. Siehe [Prüfbericht](docs/TESTBERICHT.md).

## Technische Referenzen

- [Mosquitto-Konfiguration](https://mosquitto.org/man/mosquitto-conf-5.html)
- [Mosquitto-Passwortverwaltung](https://mosquitto.org/man/mosquitto_passwd-1.html)
- [Flask: Web-Sicherheit](https://flask.palletsprojects.com/en/stable/web-security/)
- [Waitress: Servereinstellungen](https://docs.pylonsproject.org/projects/waitress/en/stable/arguments.html)

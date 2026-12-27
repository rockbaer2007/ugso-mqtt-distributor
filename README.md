# UGSo MQTT Verteiler 0.1.4

Eigenständiger MQTT-Broker mit kompakter Webverwaltung für Raspberry Pi 4 und Linux. Mehrere Zigbee2MQTT-Instanzen verbinden sich mit dem Pi. Home Assistant, ioBroker und andere Systeme können sich direkt anmelden oder über bis zu 20 ausgehende Verbindungen zu ihren eigenen MQTT-Brokern angebunden werden. Statusmeldungen und Steuerbefehle laufen in beide Richtungen über die gewählten MQTT-Topics.

**Installation und ausgehende Verbindungen auf dem konkreten Raspberry Pi sind noch nicht durch uns abgenommen.** Die automatischen Prüfungen verwenden eigene Testdaten; bestehende Geräte und HA-Installationen wurden nicht verändert.

## Enthalten

- Mosquitto als Broker für MQTT 3.1.1 / 5; eigene Konfiguration und Persistenz.
- Einstellbarer MQTT-TCP-Port und Web-Port, jeweils 1024–65535.
- Bis zu 100 MQTT-Benutzer mit eigenen Passwörtern, aktivierbar/deaktivierbar und entfernbar.
- Alle aktivierten Benutzer dürfen alle normalen Topics lesen und schreiben; keine Topic-Einschränkung. Brokerinterne `$SYS`-Topics folgen den Mosquitto-Regeln.
- Keine anonyme MQTT-Anmeldung und kein vorgegebenes Standardpasswort.
- Webverwaltung ohne Anmeldung, gebunden an eine feste private IPv4-Adresse und ein freigegebenes internes IPv4-Netz.
- Automatische Konfigurationssicherung vor Änderungen; Rücknahme bei fehlgeschlagenem Broker-Neustart.
- Drei eigene systemd-Dienste, getrennt von einer eventuell vorhandenen Mosquitto-Installation.
- Bis zu 20 ausgehende MQTT-Zielverbindungen mit eigener IP, Port, Benutzer und Passwort; mindestens vier Ziele unabhängig konfigurierbar.
- MQTT 3.1.1 oder MQTT 5 je Ausgang auswählbar. Der zentrale Broker unterstützt beide Protokolle unabhängig davon.
- Daten-Topics je Ausgang und separate Auswahl „HA-Discovery weiterleiten“; Vorlage ioBroker schaltet Discovery standardmäßig aus.
- Live-Anzeige je lokalem MQTT-Benutzer: verbunden / nicht verbunden / unbekannt, Anzahl der Clients, Client-IDs und Quell-IP. Automatische Aktualisierung etwa alle fünf Sekunden.
- Live-Anzeige auch für ausgehende Zielverbindungen, anhand der eigenen MQTT-Brückenmeldung; erfolgreicher MQTT-Verbindungsaufbau und bloß aktivierte Konfiguration bleiben getrennt.

## Pi vorbereiten

Empfohlen: Raspberry Pi OS Lite 64 Bit, aktueller Debian-Stand mit systemd, LAN-Verbindung und feste DHCP-Zuordnung für den Pi. Der Installer verwendet die vom Betriebssystem gepflegten Pakete `mosquitto`, `mosquitto-clients`, `python3-flask` und `python3-waitress`. apt benötigt Internetzugriff. Für Zielverbindungen werden MQTT-Broker-Zugangsdaten benötigt, keine HA-API-Tokens. Bei belegter dpkg-Sperre wartet die Paketinstallation bis zu fünf Minuten; Sperrdateien nicht löschen.

Der Pi braucht eine eigene freie IP-Adresse; die Beispieladresse unten muss durch seine tatsächliche Adresse ersetzt werden. Das Netz muss zur Adresse passen. HTTP wird ausschließlich mit der numerischen IP-Adresse geöffnet; Hostnamen und Reverse-Proxys sind in diesem Erststand nicht vorgesehen.

## Installation

Direkt von GitHub herunterladen:

```bash
wget https://github.com/rockbaer2007/ugso-mqtt-distributor/releases/download/v0.1.4/ugso-mqtt-distributor-0.1.4.tar.gz
wget -O SHA256SUMS.txt https://github.com/rockbaer2007/ugso-mqtt-distributor/releases/download/v0.1.4/SHA256SUMS.txt
sha256sum --ignore-missing -c SHA256SUMS.txt
```

Nur bei erfolgreicher Prüfsummenprüfung fortfahren. Alle Downloads sind unter [GitHub Releases](https://github.com/rockbaer2007/ugso-mqtt-distributor/releases) verfügbar, einschließlich ZIP.

Archiv auf den Pi kopieren und dort entpacken. Beispiel mit **fiktiver Pi-Adresse** `192.168.178.50`:

```bash
tar -xzf ugso-mqtt-distributor-0.1.4.tar.gz
cd ugso-mqtt-distributor-0.1.4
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

In der Benutzerliste bedeutet **Zugang aktiviert** nur, dass die Anmeldung erlaubt ist. Daneben zeigt die Live-Spalte grün **Verbunden**, neutral **Nicht verbunden** oder gelb **Status unbekannt**. Bei mehreren Clients am gleichen Benutzer stehen dort die Anzahl und bis zu fünf Client-IDs mit Quell-IP. Bei unvollständiger Zuordnung wird eine bekannte Mindestanzahl ausgewiesen. Die Anzeige liest ausschließlich Verbindungsprotokolle der aktuellen Broker-Instanz und gleicht sie mit aktuell bestehenden IPv4-TCP-Verbindungen am konfigurierten Listener ab. Alte Protokolleinträge alleine erzeugen keinen Online-Status. Fehlende/rotierte Protokolle oder fehlender Diagnosezugriff führen zu „unbekannt“, wenn der Zustand nicht belegt ist. `iproute2` wird dafür mit installiert.

Das Status-Polling setzt offene Formularentwürfe nicht zurück, sendet keine MQTT-Nachrichten und startet keine Dienste neu. Eine unterbrochene Webverbindung ersetzt alte Online-Anzeigen durch „unbekannt“. Die Tabelle betrifft am Pi angemeldete Benutzer; ausgehende Zielzugänge werden getrennt unter MQTT-Ziele verwaltet.

Ab 0.1.3 werden die unveränderten Mosquitto-Logzeilen einschließlich ihres standardmäßigen Unix-Zeitstempels ausgewertet. Das behebt „Status unbekannt“ bei angemeldeten Clients, wenn der Anmeldezeile im Journal ein Zeitstempel vorangestellt ist. Der Installer und spätere Benutzeränderungen setzen außerdem den Eigentümer der lesegeschützten Passwortdatei auf den Mosquitto-Dienstbenutzer; Passwort-Hashes und Zugänge bleiben erhalten.

In jeder Zigbee2MQTT-Instanz einen **anderen `base_topic`** verwenden, damit Geräte- und Steuerpfade nicht kollidieren, z. B. `zigbee_garage`, `zigbee_og`, `zigbee_keller`, `zigbee_garten`. Brokeradresse, Port und den jeweiligen Benutzer in den Clients eintragen. Direkt am Pi angemeldete MQTT-Clients abonnieren ihre Topics selbst.

Home Assistant und ioBroker an denselben Broker anschließen. Das bedeutet noch keine automatische Geräteerstellung: Discovery und die jeweilige Zigbee2MQTT-/MQTT-Integration müssen im Zielsystem passend eingerichtet sein. Bestehende MQTT-Discovery-Einträge oder Gerätezuordnungen werden vom Installer nicht migriert.

## Ausgehende Clients / MQTT-Ziele

Unter **Ausgänge / MQTT-Ziele → Weiteres MQTT-Ziel anlegen** bis zu 20 Ziele einrichten, z. B. vier getrennte HA-/ioBroker-Systeme. Pro Ziel eigene private IPv4-Adresse, Brokerport, MQTT-Protokoll und Zugangsdaten eintragen. Am Ziel muss ein MQTT-Broker laufen: Bei HA ist dies beispielsweise Mosquitto. Ein HA-HTTP-Port oder ein ioBroker-Adapter im MQTT-Client-Modus kann keine eingehenden MQTT-Verbindungen annehmen.

Unter **Daten-Topics** alle benötigten Bereiche eintragen, jeweils eine Zeile, beispielsweise:

```text
zigbee_garage/#
zigbee_og/#
zigbee_keller/#
zigbee_garten/#
tele/#
stat/#
cmnd/#
```

Diese Bereiche werden mit QoS 1 in beide Richtungen weitergeleitet, einschließlich Steuerbefehlen innerhalb dieser Bereiche. Weitere oder neu angelegte Basis-Topics müssen ergänzt werden. Die voreingestellte Zeile `zigbee2mqtt/#` passt nur zu einer Instanz mit genau diesem Basis-Topic.

**Ein Topicfilter erzeugt keine Nachrichten und keinen neuen Pfad.** Er benennt auch keine bestehenden Topics um. `zigbee2mqtt100/verteiler/#` passt beispielsweise auf ein tatsächlich gesendetes Topic `zigbee2mqtt100/verteiler/zaehlerstand`. Das gesendete Topic enthält selbst kein `#`. Für alle Nachrichten unter der Basis `zigbee2mqtt100` wäre der Filter `zigbee2mqtt100/#` passend. Topic-Namen sind groß-/kleinschreibungssensitiv; im MQTT Explorer wird ein Pfad erst durch empfangene Nachrichten sichtbar. Eine bestätigte Zielverbindung allein belegt noch keine zu diesem Filter passende Nachricht.

**HA-Discovery weiterleiten** ergänzt den vollständigen Discovery-Bereich (Standard `homeassistant/#`). Für ioBroker ausschalten, wenn nicht benötigt. Bei ausgeschalteter Discovery werden Filter wie `#`, `+/#` oder andere Filter, die Discovery einschließen würden, abgewiesen. Soll mit Discovery alles weitergeleitet werden, ist `#` als Datenfilter möglich. Ohne Discovery müssen explizite Datenbereiche gewählt werden; es gibt keinen stillschweigenden „alles außer Discovery“-Filter. Bereits an einem Ziel gespeicherte Discovery-Nachrichten werden nicht gelöscht.

Mosquitto-Zielbroker werden empfohlen. Keine zusätzliche Gegenbrücke oder weitere Schleifen zwischen denselben Brokern anlegen. Doppelte Zieladresse/Port und eine Verbindung zum eigenen Verteiler-Endpunkt werden abgewiesen. Jeder Ausgang bekommt eine dauerhafte eigene Client-ID. MQTT 5 muss am gewählten Ziel unterstützt werden; die Auswahl ändert nicht automatisch dessen Protokollunterstützung.

„Verbindung aktiviert“ bedeutet eingerichtet und eingeschaltet. Seit 0.1.4 zeigt eine zusätzliche Live-Anzeige **Verbunden – MQTT-Anmeldung bestätigt**, **Nicht verbunden**, **Deaktiviert** oder **Status unbekannt**. Sie liest die eigenen Mosquitto-Brückenmeldungen am Topic `ugso/distributor/bridges/<Ziel-ID>/state` (`1` nach erfolgreichem MQTT-Verbindungsaufbau, `0` getrennt). Ein laufender Prozess oder ein offener TCP-Port allein genügt nicht. Bei fehlender Verbindung der lokalen Statusabfrage wird keine alte grüne Anzeige weiterverwendet. Empfang passender Daten und Topic-Auswahl sind zusätzlich zu prüfen.

Hierfür erzeugt der Installer einen eigenen internen Statuszugang. Er wird unabhängig von den sichtbaren Benutzern gespeichert, erscheint nicht in der Benutzerliste und bleibt bei Updates erhalten. Ein dauerhafter lokaler MQTT-Subscriber liest ausschließlich die Brückenmeldungen; er sendet keine Nutzdaten oder Gerätebefehle. Seine Zugangsdaten stehen in rootgeschützten lokalen Dateien, nicht in Prozessargumenten oder der Status-API. Ein bestehender lokaler MQTT-Anmeldezustand wird über die Verbindungsauswertung bestätigt; ohne diesen bleibt die Zielanzeige unbekannt.

## Sicherungen und Updates

- `/etc/ugso-mqtt-distributor/`: Einstellungen, lokale Benutzer-Hashes, ausgehende Zielzugänge und Brokerkonfiguration.
- `/var/lib/ugso-mqtt-distributor/broker/`: Mosquitto-Persistenz.
- `/var/lib/ugso-mqtt-distributor/web/`: lokaler Sitzungsschlüssel.
- `/var/backups/ugso-mqtt-distributor/`: rootgeschützte Sicherungen. Keine automatische Löschung.
- `/opt/ugso-mqtt-distributor/releases/`: Programmstände; `current` verweist auf den verwendeten Stand.

Automatische Web-Sicherungen enthalten bis zu sieben Konfigurationsdateien, einschließlich Passwort-Hashes, ausgehender MQTT-Zugangsdaten sowie `status.json` und `status-client/mosquitto_sub` für die interne Anzeige, **keine vollständige Datensicherung**. Ausgehende Passwörter müssen zur Anmeldung wieder verwendbar vorliegen und stehen deshalb in den rootgeschützten Zielkonfigurationen sowie der für Mosquitto lesbaren Konfiguration. Die Status-API gibt sie nicht zurück. Ein leeres Passwortfeld erhält das gespeicherte Passwort nur bei unveränderter Ziel-IP, Port und Benutzer; bei Änderungen dieser Angaben muss es erneut eingegeben werden. Für ein vollständiges Pi-Backup zusätzlich die Persistenz und den Programmstand sichern, vorzugsweise mit gestopptem Broker oder einem konsistenten Datenträgerabbild. Sicherungsarchive vertraulich behandeln. Mosquitto speichert periodisch und bei geordnetem Beenden; nach Stromausfall können noch nicht gespeicherte Änderungen fehlen.

Für ein Update das neue Archiv separat entpacken und `sudo bash install.sh` ausführen. Bestehende Einstellungen und Passwörter bleiben erhalten; erneut übergebene Erstinstallationsparameter überschreiben sie nicht. Vorhandene App und Konfiguration werden vorher archiviert. Bei fehlgeschlagenem Dienststart wird, soweit vorhanden, der vorherige Programmverweis mit seinen Dienstdateien zurückgestellt. Schlägt auch dies fehl, sind die Sicherungen lokal wiederherzustellen. Unterbrochene Dateisystemschreibvorgänge nach einem Stromausfall erfordern gegebenenfalls ebenfalls manuelle Wiederherstellung.

Port-, Benutzer- und Zieländerungen starten nur den eigenen Broker neu, damit alte Verbindungen wirklich getrennt werden. Clients müssen automatische Wiederverbindung unterstützen. Beim Ändern des Web-Ports öffnet die Oberfläche nach wenigen Sekunden die neue Adresse.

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
node --test tests/frontend.test.cjs
python3 scripts/package.py
```

Die Python-Tests benötigen Flask. Die zusätzlichen echten Broker-Tests laufen nur auf Linux mit den vier Mosquitto-Werkzeugen und verwenden ausschließlich Loopback, temporäre Dateien und eigene Testprozesse. Sie ändern keine bestehenden Dienste und keine echten Zugangsdaten. Siehe [Prüfbericht](docs/TESTBERICHT.md) und [Linux-Prüfungen auf GitHub](https://github.com/rockbaer2007/ugso-mqtt-distributor/actions).

## Technische Referenzen

- [Mosquitto-Konfiguration](https://mosquitto.org/man/mosquitto-conf-5.html)
- [Mosquitto-Passwortverwaltung](https://mosquitto.org/man/mosquitto_passwd-1.html)
- [Flask: Web-Sicherheit](https://flask.palletsprojects.com/en/stable/web-security/)
- [Waitress: Servereinstellungen](https://docs.pylonsproject.org/projects/waitress/en/stable/arguments.html)

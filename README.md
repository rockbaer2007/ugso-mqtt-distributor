# UGSo MQTT Verteiler 0.1.13

Eigenständiger MQTT-Broker mit kompakter Webverwaltung für Raspberry Pi 4 und Linux. Mehrere Zigbee2MQTT-Instanzen verbinden sich mit dem Pi. Home Assistant, ioBroker und andere Systeme können sich direkt anmelden oder über bis zu 20 ausgehende Verbindungen zu ihren eigenen MQTT-Brokern angebunden werden. Statusmeldungen und Steuerbefehle laufen in beide Richtungen über die gewählten MQTT-Topics.

Die automatischen MQTT-Prüfungen verwenden eigene Testdaten auf isolierten Loopback-Brokern. Der aktuelle Stand der zusätzlichen Pi-Prüfung steht im [Prüfbericht](docs/TESTBERICHT.md).

## Enthalten

- Mosquitto als Broker für MQTT 3.1.1 / 5; eigene Konfiguration und Persistenz.
- Einstellbarer MQTT-TCP-Port und Web-Port, jeweils 1024–65535.
- Bis zu 100 MQTT-Benutzer mit eigenen Passwörtern, aktivierbar/deaktivierbar und entfernbar.
- Alle aktivierten Benutzer dürfen alle normalen Topics lesen und schreiben; keine Topic-Einschränkung. Brokerinterne `$SYS`-Topics folgen den Mosquitto-Regeln.
- Keine anonyme MQTT-Anmeldung und kein vorgegebenes Standardpasswort.
- Webverwaltung ohne Anmeldung, gebunden an eine feste private IPv4-Adresse und ein freigegebenes internes IPv4-Netz.
- Automatische Konfigurationssicherung vor Änderungen; Rücknahme bei fehlgeschlagenem Broker-Neustart.
- Drei eigene Basisdienste und ein unabhängiger systemd-Dienst pro MQTT-Ziel, getrennt von einer eventuell vorhandenen Mosquitto-Installation.
- Benutzer ohne zentralen Neustart nachladen; nur betroffene Clients gezielt trennen. Zieländerungen betreffen nur den jeweiligen Zieldienst.
- JSON-Einstellungsexport und geprüfter Import mit Vorschau, Sicherung und Erhalt vorhandener IDs.
- Bis zu 20 ausgehende MQTT-Zielverbindungen mit eigener IP, Port, Benutzer und Passwort; mindestens vier Ziele unabhängig konfigurierbar.
- MQTT 3.1.1 oder MQTT 5 je Ausgang auswählbar. Der zentrale Broker unterstützt beide Protokolle unabhängig davon.
- Daten-Topics je Ausgang und separate Auswahl „HA-Discovery weiterleiten“; Vorlage ioBroker schaltet Discovery standardmäßig aus.
- Live-Anzeige je lokalem MQTT-Benutzer: verbunden / nicht verbunden / unbekannt, Anzahl der Clients, Client-IDs und Quell-IP. Automatische Aktualisierung etwa alle fünf Sekunden.
- Live-Anzeige auch für ausgehende Zielverbindungen, anhand der eigenen MQTT-Brückenmeldung; erfolgreicher MQTT-Verbindungsaufbau und bloß aktivierte Konfiguration bleiben getrennt.
- ioBroker als Quelltyp am MQTT-Benutzer; HA-Discovery einzeln für erkannte Werte auswählbar. Sensor, Binärsensor, Schalter und Zahleneingabe mit stabiler eindeutiger ID.

## Pi vorbereiten

### Optionale MQTT-WebUI (0.1.13)

Der reparierte **JSON Formatter** steht unter **Plugins** bereit. Er ergänzt eine formatierte
Anzeige mit Kennzeichnung `json_formatter`; Original-Payload, Topics, Weiterleitungen und IDs
bleiben unverändert. Kein MQTT-Publish durch diesen Formatter. Bestehende Plugin-Schalter bleiben
erhalten; ein neuer Eintrag ist zunächst deaktiviert. Aktivierung/Deaktivierung über **Plugins**.
Ungültige, zu große oder zu tief verschachtelte Daten bleiben unformatiert. Die Verarbeitung erfolgt
ohne einen neuen Python-Unterprozess für jede Nachricht. Anzeigeergebnisse sind nur kurz im Speicher.

Jede Instanz erhält eine eigene Farbe. Geräte und zugehörige Linien übernehmen diese Farbe;
eine kompakte Legende zeigt die Zuordnung. Die Farben werden separat im Browser gespeichert,
damit Neuladen, Filterwechsel und zusätzliche Instanzen bestehende Farben nicht verändern.
Der zentrale Broker bleibt als orangefarbenes Sechseck erkennbar. Tasmota-Format-Topics
`tele`/`stat`/`cmnd` behalten eine gemeinsame Farbe für dasselbe Gerät.

Standardansicht: Geräte und ihre aus Topics abgeleiteten MQTT-Datenwege zum Broker.
Tasmota `tele`/`stat`/`cmnd` werden je Gerät zusammengefasst, Zigbee-Geräte nach Zigbee2MQTT-Instanz.
Einzelne Messfelder sind keine eigenen Geräte. Unter **Ansicht** bleibt der Topic-Baum auswählbar.
**$SYS anzeigen** und **Discovery anzeigen** sind direkt über der Grafik und in den Einstellungen
verfügbar, standardmäßig ausgeschaltet. Discovery betrifft `homeassistant/#` und `tasmota/discovery/#`.
Die Auswahl ist nur ein Darstellungsfilter im Browser; Abonnements und Weiterleitungen bleiben erhalten.
Die Linien sind keine Funknetzkarte und kein Nachweis einer aktiven Geräteverbindung.

Das Flow-Fenster bleibt fest 440 Pixel hoch; nur **Fullscreen** erweitert es auf Bildschirmgröße.
Die Nachrichtenliste scrollt getrennt. Viele Nachrichten lassen die Zeichenfläche nicht mehr anwachsen.

Die Message-Flow-Grafik bietet **Grafik-Einstellungen** für feste Punktgrößen, Schrift,
Abstände, Baum-/freie Anordnung, Animation und einen Topic-Bereich nur für die Anzeige.
Standardmäßig: kleine Punkte, Baumansicht, höchstens 400 Knoten, keine Animation.
Schnelle Meldungsfolgen vergrößern Punkte nicht mehr. Die Anzeigegrenze begrenzt keine MQTT-Weiterleitung.
Bei bereits installierter WebUI: `sudo bash scripts/update-mqttui-graphics.sh`.
Dieser gesicherte Grafik-Updatepfad startet ausschließlich MQTTUI neu.

`sudo bash scripts/install-mqttui.sh` ergänzt die besprochene [MQTTUI von terdia](https://github.com/terdia/mqttui)
als separaten Dienst auf Port **8088**. Die Verwaltung erhält einen Link **MQTT-WebUI**.
Der Installer sichert zuerst Programm und Einstellungen unter `/var/backups/ugso-mqtt-distributor/mqttui-*`.
Nur Webverwaltung und MQTTUI werden gestartet bzw. neu gestartet; zentraler MQTT-Broker und vorhandene
MQTT-Ziele laufen weiter. Ein eigener neuer MQTT-Zugang wird ohne Broker-Neustart nachgeladen.
Die bestehenden Benutzer, Passwörter, Topicfilter und IDs bleiben erhalten.

Wie die bestehende Verwaltung ist diese Integration **ohne zusätzliche Anmeldung im freigegebenen LAN**
nutzbar. Ein ausschließlich serverseitiger lokaler MQTTUI-Zugang übernimmt die Anmeldung. Tatsächliche
Peer-IP, numerischer Host und Origin werden vor Flask **und Socket.IO** geprüft. Keine Reverse-Proxy-
Freigabe und keine Internet-Portweiterleitung verwenden. Alle Geräte im freigegebenen Netz können
auch die Publish- und Regel-Funktionen der MQTTUI bedienen. Es werden bei Installation und Prüfung
keine Regeln, Zeitpläne oder Gerätebefehle angelegt oder ausgeführt.

MQTTUI abonniert lesend `#` und `$SYS/#`, zeigt Nachrichten, Suche, Graph und Brokerstatus. Veröffentlichungen
sind anschließend bewusste Benutzeraktionen. Die Nachrichten-Historie auf Datenträger ist zunächst
ausgeschaltet; MQTTUI verwaltet ihre Benutzer-, Regel- und Brokerdaten separat unter `/var/lib/ugso-mqttui`.
Die MQTT-Zugangsdaten liegen gruppenlesbar ausschließlich für den eigenen Dienst unter `/etc/ugso-mqttui`.
Ein Export der Verteiler-Einstellungen ersetzt keine Sicherung dieser separaten MQTTUI-Dateien.
Bei einer späteren Änderung von Broker-IP, Port oder Netz den optionalen Installer erneut ausführen.

Upstream wird unverändert aus Revision `ec08e99df1a3081957537bed1aca1e726b3eab51` bezogen,
mit SHA-256 geprüft und in einer eigenen Python-Umgebung installiert. Die MIT-Lizenz bleibt im
Upstream-Verzeichnis erhalten. MQTTUI nutzt externe Frontend-Bibliotheken; für deren ersten Abruf
kann der Browser Internetzugriff benötigen. Der Link funktioniert erst nach der optionalen Installation.

Empfohlen: Raspberry Pi OS Lite 64 Bit, aktueller Debian-Stand mit systemd, LAN-Verbindung und feste DHCP-Zuordnung für den Pi. Der Installer verwendet die vom Betriebssystem gepflegten Pakete `mosquitto`, `mosquitto-clients`, `python3-flask` und `python3-waitress`. apt benötigt Internetzugriff. Für Zielverbindungen werden MQTT-Broker-Zugangsdaten benötigt, keine HA-API-Tokens. Bei belegter dpkg-Sperre wartet die Paketinstallation bis zu fünf Minuten; Sperrdateien nicht löschen.

Der Pi braucht eine eigene freie IP-Adresse; die Beispieladresse unten muss durch seine tatsächliche Adresse ersetzt werden. Das Netz muss zur Adresse passen. HTTP wird ausschließlich mit der numerischen IP-Adresse geöffnet; Hostnamen und Reverse-Proxys sind in diesem Erststand nicht vorgesehen.

## Installation

Direkt von GitHub herunterladen:

```bash
wget https://github.com/rockbaer2007/ugso-mqtt-distributor/releases/download/v0.1.13/ugso-mqtt-distributor-0.1.13.tar.gz
wget -O SHA256SUMS.txt https://github.com/rockbaer2007/ugso-mqtt-distributor/releases/download/v0.1.13/SHA256SUMS.txt
sha256sum --ignore-missing -c SHA256SUMS.txt
```

Nur bei erfolgreicher Prüfsummenprüfung fortfahren. Alle Downloads sind unter [GitHub Releases](https://github.com/rockbaer2007/ugso-mqtt-distributor/releases) verfügbar, einschließlich ZIP.

Archiv auf den Pi kopieren und dort entpacken. Beispiel mit **fiktiver Pi-Adresse** `192.168.178.50`:

```bash
tar -xzf ugso-mqtt-distributor-0.1.13.tar.gz
cd ugso-mqtt-distributor-0.1.13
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

## ioBroker als Quelle und Discovery je Wert

1. Beim MQTT-Benutzer **Bearbeiten** öffnen, Quelltyp **ioBroker** auswählen und dessen tatsächlichen Topic-Präfix eintragen, beispielsweise `ioBroker`. Passwort leer lassen, um es zu erhalten.
2. **HA-Discovery für diesen Benutzer zulassen** aktivieren. Diese Auswahl ändert keine Lese-/Schreibrechte und veröffentlicht alleine noch keine Entitäten.
3. ioBroker sendet die gewünschten Werte an diesen Broker. Unter **ioBroker-Werte / HA-Discovery → Werte neu laden** erscheinen skalare Werte und skalare JSON-Felder. ioBroker-Objekte mit `val`, `ack` und Zeitmetadaten verwenden den eigentlichen `val`-Inhalt.
4. Am einzelnen Wert **Discovery bearbeiten** wählen und ausdrücklich **Diesen Wert per HA-Discovery bereitstellen** ankreuzen. Name, Typ, Einheit, Geräteklasse und bei Sensoren Zustandsklasse festlegen. Andere Werte bleiben abgewählt.
5. Für HA-Ziele sowohl den ursprünglichen Datenbereich, z. B. `ioBroker/#`, als auch den passenden Discovery-Präfix weiterleiten. Discovery an einem Ziel alleine transportiert keine Zustandswerte.

Die Quellenzuordnung erfolgt über konkrete, nicht überlappende Topic-Präfixe. Normale MQTT-Zustellungen enthalten nicht den Publisher-Benutzernamen: Der Quelltyp ist eine Konfiguration am Benutzer, kein Nachweis, welcher Benutzer eine einzelne Nachricht veröffentlicht hat. Andere Benutzer behalten ihre vollen Topic-Rechte. Groß-/Kleinschreibung beachten.

Sensoren lesen Werte; Binärsensoren verwenden einstellbare Ein-/Aus-Payloads. Schalter und Zahleneingaben brauchen zusätzlich ein konkretes Befehls-Topic innerhalb des zugeordneten Quellbereichs. Der ioBroker-Datenpunkt muss dieses Topic abonnieren und den gesendeten Rohwert passend verarbeiten. Befehle werden ohne Retain konfiguriert. Discovery veröffentlicht Konfigurationen, keine Gerätebefehle.

Die eindeutige ID wird aus gespeicherter Installations-ID sowie unverändertem Topic/JSON-Pfad gebildet. Name, Einheit und erneutes Aktivieren behalten diese ID. **Topic, JSON-Pfad oder Entitätstyp ändern** kann eine andere HA-Entität ergeben; Typwechsel ändern die HA-Domäne. Bereits vorhandene HA-Entitäten werden nicht automatisch übernommen. Bestehende Benutzernamen, Zugangsdaten, Ziel-IDs und Daten-Topics bleiben beim Update erhalten.

Abwählen entfernt ausschließlich die von dieser Installation verwaltete Discovery-Konfiguration durch eine leere Retain-Nachricht. Fremde Discovery-Konfigurationen und die ursprünglichen Werte bleiben erhalten. Die Datei `discovery.json` enthält Installations-ID, Auswahl und bis zu 500 erkannte Werte einschließlich letzter Wertvorschau; sie liegt rootgeschützt und gehört zur Sicherung. JSON-Erkennung ist auf fünf Ebenen, 32 skalare Felder pro Nachricht und 64 KiB begrenzt. Es werden keine ioBroker-Objektmetadaten wie Einheiten automatisch behauptet: Diese Angaben werden im Editor geprüft und festgelegt.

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

Diese Bereiche werden mit höchstens QoS 1 weitergeleitet. Bei aktivierter Option „Zigbee-Rückweg auf Steuerbefehle begrenzen“ laufen Zigbee-Zustände nur vom Verteiler zum Ziel. Zurück erlaubt sind `/set`, `/get` sowie `/bridge/request/...`, auch bei Gerätenamen mit Schrägstrichen. So überschreiben alte Statusmeldungen eines Zielbrokers keine aktuellen Zustände. Erkannt werden vollständige Basisfilter wie `zigbee2mqtt/#`, `zigbee_garten/#` und `z2m/#`; für abweichende oder globale Filter wird keine automatische Zigbee-Einschränkung behauptet. Andere Datenbereiche bleiben bidirektional. Weitere oder neu angelegte Basis-Topics müssen ergänzt werden.

**Ein Topicfilter erzeugt keine Nachrichten und keinen neuen Pfad.** Er benennt auch keine bestehenden Topics um. `zigbee2mqtt100/verteiler/#` passt beispielsweise auf ein tatsächlich gesendetes Topic `zigbee2mqtt100/verteiler/zaehlerstand`. Das gesendete Topic enthält selbst kein `#`. Für alle Nachrichten unter der Basis `zigbee2mqtt100` wäre der Filter `zigbee2mqtt100/#` passend. Topic-Namen sind groß-/kleinschreibungssensitiv; im MQTT Explorer wird ein Pfad erst durch empfangene Nachrichten sichtbar. Eine bestätigte Zielverbindung allein belegt noch keine zu diesem Filter passende Nachricht.

**HA-Discovery weiterleiten** sendet den vollständigen Discovery-Bereich (Standard `homeassistant/#`) nur zum Ziel. Zurück ist lediglich dessen neue, nicht gespeicherte `homeassistant/status`-Meldung erlaubt. Fremde Discovery-Konfiguration wird nicht zurückimportiert. Für ioBroker Discovery ausschalten, wenn nicht benötigt. Bei ausgeschalteter Discovery werden Filter wie `#`, `+/#` oder andere Filter, die Discovery einschließen würden, abgewiesen. Bereits am Ziel gespeicherte Discovery-Nachrichten werden nicht gelöscht. Beim Wiederverbinden werden gespeicherte Zigbee-Steuerbefehle verworfen; neue Befehle sollten immer ohne Retain gesendet werden.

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

Ab 0.1.6 laden Benutzeränderungen die Passwortdatei per SIGHUP nach. Bei Deaktivierung, Entfernen oder Passwortwechsel trennt der Controller ausschließlich die anhand aktueller Anmeldeprotokolle und TCP-Sockets zugeordneten Clients (`ss -K`). Fehlt eine vollständige Zuordnung oder unterstützt das System die gezielte Trennung nicht, wird die Änderung zurückgenommen; es gibt keinen automatischen globalen Neustart als Ersatz. Unveränderte Benutzer und Zielverbindungen bleiben verbunden. Der Linux-Kernel muss die Socket-Trennung unterstützen und dem root-Controller NET_ADMIN erlauben.

Jedes Ziel läuft als eigener Dienst `ugso-mqtt-target@<Ziel-ID>.service`. Nur geänderte Ziele werden neu verbunden; eine reine Namensänderung benötigt keine neue Sitzung. Nur die Änderung des zentralen MQTT-Ports startet den Broker neu. Der Web-Port startet nur den Webdienst neu. Beim Installieren dieses Architekturupdates werden die Dienste einmal neu gestartet; spätere normale Änderungen sind getrennt.

### Einstellungen exportieren und importieren

Unter „Sicherung, Export und Import“ lädt **Einstellungen exportieren** eine JSON-Datei herunter. Sie enthält Servereinstellungen, Benutzer mit Mosquitto-Passworthashes, Zielzugangsdaten und Discovery-Zuordnungen mit ihren IDs. Sie enthält keine MQTT-Messwerte, Broker-Persistenz oder internen Statuszugänge. **Die Datei enthält unverschlüsselte Zielpasswörter und Passworthashes: vertraulich und geschützt aufbewahren.** Der Download benötigt dieselbe LAN-, Origin- und CSRF-Prüfung wie Änderungen und wird nicht gecacht.

Datei auswählen, **Import prüfen**, die Vorschau lesen und anschließend **Import übernehmen**. Vor der Übernahme wird automatisch gesichert. Gleiche Benutzernamen und Ziel-/Discovery-IDs werden aktualisiert; zusätzliche vorhandene Einträge bleiben erhalten. Die lokale IP und Netzwerkfreigabe werden nicht importiert. Abweichende Discovery-Installations-IDs werden bei vorhandenen Werten abgewiesen, um Entitäts-IDs zu erhalten. Vorhandene lokale Messwerte bleiben unverändert. Eine unveränderte Exportdatei wieder zu importieren startet keine Verbindungen neu. Wurde die Konfiguration seit der Vorschau geändert, muss erneut geprüft werden. Der Export ersetzt kein vollständiges Pi-Backup.

### Gespeicherte Meldungen beim Verbinden (0.1.7)

0.1.6 konnte bei voller Paho-Versandwarteschlange Teile einer großen gespeicherten MQTT-Menge verwerfen. Dadurch konnten Geräte trotz bestätigter Zielverbindung in HA nicht verfügbar bleiben. 0.1.7 verwendet eine getrennte, begrenzte Zwischenablage und versucht den Versand erneut, sobald die Warteschlange Platz hat. MQTT-Netzwerk-Callbacks warten nicht gegenseitig aufeinander. Die Zwischenablage ist je Richtung auf 4096 Nachrichten und 16 MiB begrenzt. Bei Überlast wird ausschließlich der eigene Zieldienst neu aufgebaut; die zentrale Verbindung bleibt bestehen. Gespeicherte Zustände werden beim Wiederverbinden erneut gelesen.

Ein zusätzlicher Test spielt 120 gespeicherte Werte in Ziele mit absichtlich auf zwei Nachrichten begrenzter Paho-Warteschlange und nur einer gleichzeitig unbestätigten Nachricht ein. Er muss alle Werte über MQTT 5 und MQTT 3.1.1 erhalten. Der Fehler wurde mit 0.1.6 reproduziert; die normalen kleinen Brokerprüfungen hatten diesen Lastfall nicht erfasst. Zusätzliche Linux-Prüfungen verwenden Paho 2.1.0 wie Debian Trixie.

Für ein bestehendes System kann `sudo bash scripts/update-preserving-settings.sh` nach Download und Prüfsummenprüfung des Archivs verwendet werden. Es sichert zuerst Programm und Einstellungen, installiert, führt isolierte Loopback-Tests aus und prüft anschließend unveränderten Export/Import sowie vorhandene Zielverbindungen. Es aktiviert keine Benutzer oder ioBroker-Skripte und sendet keine Gerätebefehle.

## Status und Abschalten

```bash
systemctl status ugso-mqtt-broker ugso-mqtt-controller ugso-mqtt-web
journalctl -u ugso-mqtt-broker -u ugso-mqtt-controller -u ugso-mqtt-web --since '-10 min'
sudo bash uninstall.sh
```

`uninstall.sh` deaktiviert ausschließlich die UGSo-Basisdienste und deren Zieldienste. Programme, Einstellungen, MQTT-Persistenz, Benutzer und Sicherungen bleiben erhalten. Andere Mosquitto-Dienste werden nicht verändert.

## Prüfungen

```bash
python3 -m unittest discover -s tests -v
bash -n install.sh
bash -n uninstall.sh
node --check distributor/static/app.js
node --test tests/frontend.test.cjs
python3 scripts/package.py
```

Die Python-Tests benötigen Flask und Paho MQTT. Die zusätzlichen echten Broker-Tests laufen nur auf Linux mit den vier Mosquitto-Werkzeugen und verwenden ausschließlich Loopback, temporäre Dateien und eigene Testprozesse. Sie ändern keine bestehenden Dienste und keine echten Zugangsdaten. Siehe [Prüfbericht](docs/TESTBERICHT.md) und [Linux-Prüfungen auf GitHub](https://github.com/rockbaer2007/ugso-mqtt-distributor/actions).

## Beispiel: Zigbee2MQTT-JSON in ioBroker

Das [Keller-Skript 1.1.2](examples/zigbee2mqtt-keller/) zerlegt empfangene Zigbee2MQTT-JSON-Nachrichten in gemeinsame Ist-/Befehlsdatenpunkte. Es verwendet den ioBroker-Adapter `mqtt.0`, originale MQTT-Topics und Zigbee2MQTT-`exposes` für Bool-Schalter, Rollen, Einheiten und erlaubte Schreibwerte. Start und Empfang senden keine Gerätebefehle; nur neue ausdrückliche Schreibzugriffe mit `ack=false` können den MQTT-Rückweg nutzen.

Vor der Nutzung bestehendes Skript und Einstellungen sichern, CONFIG prüfen und zunächst `MODE: 'preview'` sowie `ENABLE_COMMANDS: false` verwenden. Der unveränderte Beispielstand enthält die bisherigen Betriebswerte `apply` / `true`; nicht ungeprüft starten. Der Installer installiert oder startet das Beispiel nicht in ioBroker.

[Anleitung DE](examples/zigbee2mqtt-keller/README.md) · [EN](examples/zigbee2mqtt-keller/README.en.md) · [FR](examples/zigbee2mqtt-keller/README.fr.md) · [Dokumentation auf Domain 1](https://opensource.ugso-software.de/projects/mqtt-distributor/) · [Domain 2](https://ugso-opensource.net/projects/mqtt-distributor/)

## Technische Referenzen

- [Mosquitto-Konfiguration](https://mosquitto.org/man/mosquitto-conf-5.html)
- [Mosquitto-Passwortverwaltung](https://mosquitto.org/man/mosquitto_passwd-1.html)
- [Home Assistant MQTT Discovery](https://www.home-assistant.io/integrations/mqtt/#mqtt-discovery)
- [Flask: Web-Sicherheit](https://flask.palletsprojects.com/en/stable/web-security/)
- [Waitress: Servereinstellungen](https://docs.pylonsproject.org/projects/waitress/en/stable/arguments.html)

# Prüfbericht MQTT Verteiler

## Version 0.1.13 – JSON Formatter

Das Upstream-Beispiel lieferte `transform`, während dessen Runner nur `publish` und `log`
ausführte. Die UGSo-Kompatibilitätsschicht verarbeitet das Formatter-Ergebnis nun als separate
Anzeige-Metadaten. Original-Payload, Topic, Broker-Zuordnung und Zeitstempel bleiben erhalten.
Der Formatter veröffentlicht keine MQTT-Nachrichten und startet keinen Unterprozess je Nachricht.
Ungültige, übergroße oder zu tief verschachtelte Daten bleiben unverändert. Anzeige-Caches sind begrenzt.

Lokale Prüfung: 100 Python-Prüfungen erfolgreich, sechs Linux-Prüfungen lokal übersprungen;
15 Node-Prüfungen erfolgreich. Der Test mit der festgelegten MQTTUI-Version prüft Plugin zunächst
aus, temporär ein, Ausgabe und API-Historie, ungültiges JSON, Vorschau, wieder aus sowie unveränderte
Plugin-ID und UI-Konfiguration. Spy-Prüfungen bestätigen null MQTT-Publish-Aufrufe und null
Formatter-Unterprozesse. Frontend-Prüfungen decken beide Reihenfolgen von Original-/Formatter-Ereignis
und die Trennung nach Broker, Payload und Zeitstempel ab. Im lokalen Chrome-Browser wurden Plugin-
Eintrag, Enable/Disable und die sichtbare Kennzeichnung der formatierten synthetischen Nachricht geprüft.

Der gesicherte WebUI-Updater führt auf dem Pi denselben isolierten Test ohne MQTT-Verbindung aus,
prüft anschließend die reine Vorschau des laufenden Webdienstes und vergleicht vorhandene UI-Broker,
Benutzer, Regeln, Plugins und IDs. Ein neuer Formatter-Eintrag ist deaktiviert, bestehende Schalter
bleiben erhalten. Die tatsächliche Installation und Abschlussprüfung von 0.1.13 auf .167 steht noch aus.

## Version 0.1.12 – Farben je Instanz

Instanzen, zugeordnete Geräte und Linien teilen sich eine Farbe. Die Farbzuordnung liegt in einem
separaten Browser-Speicher; der bisherige Speicher für Grafik-Einstellungen wird beim Laden nicht
verändert. Neue Instanzen erhalten unbenutzte Farben, ohne bestehende Zuordnungen zu verschieben.
Der Broker bleibt orange und sechseckig. Die Legende zeigt nur in der Grafik dargestellte Quellen.
Topic-Baum und Geräteansicht verwenden dieselbe Zuordnung. Nach einer Meldungsanimation wird die
ursprüngliche Linienfarbe wiederhergestellt. MQTT-Konfigurationen und IDs werden nicht geändert.

Zwölf Node-Prüfungen erfolgreich: gleiche Farbe für Instanz/Geräte/Linien, unterschiedliche Farben
für fünf konkrete Basis-Topics sowie 24 synthetische Instanzen, Erhalt bei Neuladen und neuer Instanz,
unveränderte Graph-IDs und Wiederherstellung nach Animation. Lokaler Chrome-Test mit vier synthetischen
Zigbee2MQTT-Instanzen und Tasmota-Format: fünf unterschiedliche Legendenfarben und farbige Gerätezweige,
nach Neuladen identische Farben; Zeichenfläche weiterhin 440 Pixel. Keine Gerätebefehle gesendet.
Installation und Sichtprüfung von 0.1.12 auf dem Pi stehen noch aus; das Update-Skript sichert vorher
und prüft Broker-/Zielprozess-IDs sowie den Erhalt der Konfiguration.

## Version 0.1.11 – Geräteansicht und Grafikfilter

Zwei reine Anzeigefilter blenden `$SYS/#`, `homeassistant/#` und `tasmota/discovery/#` standardmäßig
aus. Die Topics bleiben im UI-Speicher erhalten und werden vor dem Knotenlimit gefiltert.
Die Auswahl wird im bestehenden Browser-Speicher gespeichert; bisherige Größen-/Layoutwerte bleiben
erhalten. Es werden keine MQTT-Abonnements, Weiterleitungen oder Gerätezustände geschrieben.

Die Standardansicht fasst Tasmota-Topics je Gerät zusammen und zeigt Zigbee-Geräte unter ihrer
Zigbee2MQTT-Instanz. Namen mit Schrägstrichen werden anhand vorhandener übergeordneter Topics
zusammengefasst. Unbekannte Formate sind als Topicgruppen gekennzeichnet. Die Darstellung leitet
Datenwege aus Topics ab; sie ist weder eine Funknetzkarte noch ein Nachweis aktiver Verbindungen.
Der bisherige Topic-Baum bleibt auswählbar.

Acht Node-Prüfungen erfolgreich: beide Filter einzeln und zusammen, normale STATUS/config-Topics
weiter sichtbar, Gerätezuordnung, bestehende Größen-/Timer-/Knotenbegrenzungen. Lokaler Chrome-Test:
beide Checkboxen zunächst aus, Ein-/Ausschalten, Erhalt nach Neuladen und Gerätepfad Broker →
Zigbee2MQTT-Instanz → Gerät. Zeichenfläche weiter 440 Pixel hoch; ausschließlich synthetische Daten.
Die Installation und Sichtprüfung dieses Stands auf dem Pi stehen noch aus. Keine Gerätebefehle gesendet.

## Version 0.1.10 – feste Flow-Höhe

Nach Installation von 0.1.9 wurden weiterhin MQTT-Nachrichten empfangen, während die Grafik leer
wirkte. Die Live-Diagnose zeigte eine über 33.000 Pixel hohe Zeichenfläche. Der vorherige lokale
Test ohne größere Nachrichtenliste hatte diesen Flex-/Canvas-Höheneffekt nicht erfasst.

0.1.10 begrenzt das normale Flow-Fenster auf 440 Pixel und lässt nur Fullscreen auf Bildschirmgröße
wechseln. Die Nachrichtenliste scrollt getrennt. Freie Anordnung ohne Bewegung erhält explizite,
verteilte Positionen. Einstellungen und MQTT-Konfiguration werden nicht zurückgesetzt.

Lokaler Chrome-Nachtest mit 1.500 synthetischen Topics und 100 längeren Nachrichten: 400 Knoten,
440 Pixel Flow-Höhe, 438 Pixel innere Zeichenfläche; Fullscreen nutzt den Browserbildschirm.
Nach Neuladen wieder 440 Pixel. Fünf Node-Prüfungen erfolgreich, einschließlich endlicher Positionen
in beiden Achsen bei ausgeschalteter Bewegung. Der vorhandene MQTTUI-Smoke-Test ist erfolgreich.
Die Pi-Installation dieses Korrekturstands steht noch aus. Keine Gerätebefehle gesendet.

## Version 0.1.9 – lesbare Message-Flow-Grafik

Die ursprüngliche Pulsanimation erhöhte die aktuelle Knotengröße bei jeder Meldung.
Überlappende Rücksetztimer konnten diese Größe dauerhaft anwachsen lassen. Der UGSo-Wrapper
setzt jetzt feste Größen und verwendet höchstens einen gemeinsamen Animationstimer. Er verhindert
außerdem die doppelte Initialisierung des Root-Elements. Die Upstream-Dateien bleiben unverändert.

Lokale Prüfung: 95 Python-Prüfungen erfolgreich, sechs Linux-Prüfungen unter Windows übersprungen;
vier Node-Prüfungen erfolgreich, darunter 3.000 synthetische Topics und 10.000 schnelle Meldungen.
Der Smoke-Test mit der festgelegten MQTTUI-Version prüft die eingebundenen Assets, die Reihenfolge
der Skripte und den weiterhin wirksamen LAN-/Origin-Schutz ohne reale MQTT-Verbindung.
Im lokalen Chrome-Test wurden Dialog, Übernehmen, Topic-Filter und Erhalt der Einstellungen nach
Neuladen geprüft. Es wurden ausschließlich synthetische Topics verwendet und keine Gerätebefehle gesendet.

Das separate Grafik-Update sichert den Wrapper, Einstellungen und UI-Daten. Es startet nur MQTTUI;
danach prüft es unveränderte Prozess-IDs von Broker und Zielen sowie erhaltene Konfiguration.
Die Ausführung dieses Updates auf dem Pi und die anschließende Live-Sichtprüfung stehen noch aus.

## Version 0.1.7 – vollständige gespeicherte Nachrichtenmengen

Die zusätzliche End-to-End-Prüfung nach dem Update 0.1.6 zeigte: Der zentrale Broker hatte aktuelle Online-Zustände, während am HA-Ziel ältere Offline-Zustände gespeichert waren. Nach einer neuen HA-Online-Meldung wurden die echten Quellzustände erneut übertragen; keine Gerätebefehle wurden gesendet. Ein neuer isolierter Lasttest reproduzierte den Verlust bei voller Paho-Versandwarteschlange. Die bisherigen kleinen Tests waren hierfür nicht ausreichend.

0.1.7 ergänzt eine FIFO-Zwischenablage mit erneutem Versand, ohne MQTT-Netzwerk-Callbacks zu blockieren. Der neue Test verlangt die vollständige Rücklesung von 120 gespeicherten Werten bei auf zwei Nachrichten begrenzter Zielwarteschlange und nur einem gleichzeitig unbestätigten Paket, jeweils über MQTT 5 und MQTT 3.1.1. Ein weiterer Test prüft Reihenfolge und Speicher-/Anzahlbegrenzung. Zusätzlich wird unter Linux Paho 2.1.0 geprüft.

0.1.7 ist ausgeliefert und auf dem Raspberry Pi installiert. [Linux-CI](https://github.com/rockbaer2007/ugso-mqtt-distributor/actions/runs/52140823456): 94 erfolgreiche Prüfungen plus separater root-Test sowie erneut 94 Prüfungen mit Paho 2.1.0; Node-Oberflächentest, Syntax und Paketbau erfolgreich. Auf Windows 89 erfolgreich und sechs Linux-Prüfungen übersprungen. Das Update-/Prüfskript auf dem Pi wurde erfolgreich abgeschlossen, einschließlich aller 95 Python-Prüfungen, Konfigurationserhalt und unverändertem Export/Import ohne Broker-/Zielneustart.

Nach dem Update blieben beide Ziele verbunden. Die automatische Wiederherstellung wurde ohne weitere manuelle HA-Online-Meldung bestätigt: 402 geprüfte Haus-, 40 Garten- und 90 Keller-Entitäten waren nicht mehr `unavailable`. Bereits unbekannte optionale Werte wurden nicht künstlich gesetzt. Im anschließenden passiven Beobachtungsfenster änderten sich zehn Haus- und vier Keller-Zustände in HA. In ioBroker kamen bei allen vier Datenbereichen neue Zeitstempel an; drei Bereiche lieferten auch neue Werte. Alle verglichenen ioBroker-IDs blieben unverändert. Dies ist ein kurzer Nachtest, kein neuer Langzeitnachweis für jeden Sensor.

Ein eigener MQTT-Testbenutzer wurde unter 0.1.7 erneut angemeldet und gezielt deaktiviert. Alle sechs vorher bestehenden TCP-Verbindungen und beide Ziele blieben verbunden; der Testbenutzer wurde entfernt. Der Konfigurationsexport war vor/nach diesem Test identisch. Keine Geräte wurden geschaltet. Private Originalmesswerte und Zugangsdaten bleiben außerhalb dieses Berichts.

## Version 0.1.6 – getrennte Zieldienste und Einstellungsübertragung

Lokale Prüfung: 88 Python-Prüfungen unter Windows erfolgreich; sechs Linux-Prüfungen werden dort übersprungen. Der Node-Oberflächentest ist erfolgreich. Die [Linux-CI](https://github.com/rockbaer2007/ugso-mqtt-distributor/actions/runs/52138854101) ist ebenfalls erfolgreich: 93 Prüfungen unter dem normalen CI-Benutzer und der zusätzliche root-Test zur gezielten Socket-Trennung. Echte MQTT-5-/3.1.1-Verbindungen und die Trennung wurden ausschließlich an isolierten Loopback-Brokern geprüft.

- Ein unveränderter Export kann ohne Broker-Neustart, Passwort-Nachladen, Client-Trennung oder Zielneustart importiert werden. IDs, Passwort-Hashes und vorhandene lokale Messwerte bleiben erhalten.
- Import-Vorschau schreibt keine Einstellungen. Übernahme erfordert einen zur geprüften Datei und zum aktuellen Konfigurationsstand passenden Token; geänderte Einstellungen erfordern eine neue Vorschau. Zusätzliche vorhandene Einträge bleiben erhalten.
- Manipulierte Hashes, Ziel-/Discovery-IDs, fremde Discovery-Besitzlisten und nicht unterstützte Felder werden abgewiesen. Vorhandene Discovery-Installations-IDs werden nicht ersetzt. Fehlgeschlagene Übernahme stellt Konfiguration und Discovery-Zuordnungen zurück.
- Export ist nur als POST mit LAN-, Host-, Origin- und CSRF-Prüfung erreichbar, wird als JSON-Download angeboten und nicht gecacht. Er enthält notwendige Zielpasswörter und Benutzer-Hashes; private Messwerte und interne Statuszugänge fehlen.
- Benutzer-Deaktivierung lädt nur die Passwortdatei nach und trennt nur zugeordnete Clients. Fehlende Zuordnung nimmt die Änderung zurück. Zieländerung startet nur den betroffenen Zieldienst; reine Namensänderung benötigt keine neue Sitzung.
- Neue isolierte Linux-Prüfung: alte Offline-/Discovery-Meldungen bleiben am Ziel; neue Zustände laufen weiter zum Ziel; synthetische Befehle funktionieren zurück, auch bei Namen mit Schrägstrichen. MQTT 5 und MQTT 3.1.1 werden verwendet. Ein einzelner Zielneustart lässt die anderen Sitzungen und Brokerprozesse bestehen.

Auf dem tatsächlichen Pi ist 0.1.6 installiert. Export, Vorschau und unveränderter Import wurden erfolgreich geprüft. Ein eigener temporärer Benutzer wurde angemeldet und gezielt deaktiviert; die sechs vorher bestehenden TCP-Verbindungen und beide MQTT-Ziele blieben verbunden. Der Testbenutzer wurde entfernt. Der Export war vor/nach diesem Test identisch. Server-, Benutzer- und Zielkonfigurationen samt IDs stimmen mit der Sicherung vor dem Update überein. Das Problem mit großen gespeicherten Nachrichtenmengen ist separat unter 0.1.7 dokumentiert. Keine Geräte wurden geschaltet. Private Einstellungen und Originalmesswerte werden nicht veröffentlicht.

## Version 0.1.5 – ioBroker-Quelle und Discovery je Wert

27.12.2026: 74 Python-Prüfungen auf einem Raspberry Pi 4 mit Debian Trixie/aarch64 erfolgreich, einschließlich vier isolierter Linux-Integrationstests. Unter Windows 70 erfolgreich und vier Linux-Tests übersprungen; Node-Oberflächentest ebenfalls erfolgreich. Auch die [Linux-CI mit allen 74 Prüfungen, Node-Test, Syntax und Paketbau](https://github.com/rockbaer2007/ugso-mqtt-distributor/actions/runs/52111123800) ist erfolgreich.

- Frische private Sicherung von Konfiguration und Programmstand vor der Installation. Vorher-/Nachher-Vergleich bestätigt unveränderte Servereinstellungen, vorhandene Benutzer/Passwort-Hashes und Zielverbindungen/IDs. Ein bestehender Testbenutzer wurde anschließend ausdrücklich als ioBroker-Quelle vorbereitet; andere Benutzer blieben unverändert.
- Alle drei installierten Dienste aktiv; der neue Discovery-Dienst verbindet sich authentifiziert mit dem lokalen Broker. Die vorhandene ausgehende Zielverbindung wurde wieder als verbunden bestätigt.
- Eigener temporärer Benutzer und eigener Topicbereich am installierten Pi: skalaren `val`-Inhalt aus JSON erkannt; Wert zunächst abgewählt. Über die echte Weboberfläche ausgewählt, Name/Einheit/Geräteklasse/Zustandsklasse gespeichert und bestätigte Discovery-Publikation geprüft. Eindeutige ID erhalten, Abwahl verarbeitet, Testzugang und retained Testzustand bereinigt.
- Vorab geprüft, dass Testdaten und Test-Discovery-Präfix von keinem konfigurierten Ausgang weitergeleitet werden. Keine Gerätebefehle und keine neuen Testentitäten in produktiven HA-Systemen.
- Isolierter echter Mosquitto: Auswahl nur eines von zwei Werten, retained Discovery-Rücklesung, ursprünglicher Zustand unverändert, Abwahl entfernt nur eigene Konfiguration; fremde Discovery bleibt erhalten; erneutes Aktivieren nutzt dieselbe ID.
- Unit-Tests: überlappende Quellen abgewiesen, ioBroker-Metadaten ausgeblendet, JSON-Erkennung begrenzt, stabile IDs nach erneutem Einlesen, beide Freigabestufen, Zahlen-/Einheitenprüfung und Befehls-Topic innerhalb des Quellbereichs.
- Oberflächenkorrekturen: unpassende Typfelder werden ausgeblendet; laufende Wert-/Publikationsanzeige aktualisiert sich ohne Verlust offener Formularentwürfe.

Die Prüfung bestätigt Discovery-Payloads am Broker und die Webverwaltung. Ein vollständiger HA-Entitätstest ist damit nicht behauptet: Die produktive HA-Installation wurde für diese Prüfung nicht umkonfiguriert. Private Originalmesswerte, Passwörter und Protokolle werden nicht veröffentlicht.

## Version 0.1.4 – Live-Status der MQTT-Ziele

27.12.2026: 65 Python-Tests und ein Node-Oberflächentest unter Linux erfolgreich. [Linux-Prüfung](https://github.com/rockbaer2007/ugso-mqtt-distributor/actions/runs/52103482463).

- Je Ziel wird die native Mosquitto-Brückenmeldung 1/0 ausgewertet. Das Vorhandensein eines Prozesses oder offener Port reicht nicht.
- Dauerhafter Status-Subscriber nutzt rootgeschützte Clientkonfiguration und einen eigenen internen Zugang. Bestehende Benutzer-Hashes und Zielkonfigurationen bleiben unverändert. Identität bleibt bei Wiederholung erhalten; Sicherung enthält die nötigen Dateien; Status-Antwort enthält keine internen Passwörter.
- Fehlende Meldung, fehlender lokaler MQTT-Sitzungsnachweis und beendeter Status-Subscriber ergeben unbekannt statt einer alten grünen Anzeige. Deaktivierte Ziele bleiben deaktiviert.
- Der echte Drei-Broker-Test prüft zusätzlich den Subscriber mit tatsächlicher Authentifizierung: beide Ziele verbunden; nach Abschalten des zweiten Zielbrokers ändert dessen Meldung den Status zu nicht verbunden. Keine neuen Nutzdaten oder Schaltbefehle durch die Statusanzeige.
- Node-Test deckt Zielstatus-Wechsel und Status unbekannt nach Verbindungsfehler ab; Formularentwürfe bleiben erhalten.
- Auf Windows 62 Python-Tests plus Node-Test erfolgreich, drei Linux-Integrationstests übersprungen; unter Linux werden alle 65 ausgeführt.

Anzeige und Topic-Auswahl am tatsächlichen Pi/Ziel bleiben nach dem Update zu bestätigen. Alle automatischen Brokerprüfungen liefen isoliert auf Loopback mit Testdaten. Ein Topicfilter erzeugt keine Nachrichten; ein nicht vorhandener Datenpfad ist durch diese Statusprüfung alleine nicht behoben.

## Version 0.1.3 – unveränderte Zeitstempel im Broker-Protokoll

27.12.2026: 56 Python-Tests und ein Node-Oberflächentest unter Linux erfolgreich. [Linux-Prüfung](https://github.com/rockbaer2007/ugso-mqtt-distributor/actions/runs/52102304008).

- Ursache für „Status unbekannt“ bei angemeldeten Clients: Der Mosquitto-Zeitstempel bleibt in `journalctl` innerhalb des Felds `MESSAGE` erhalten. Der Parser erwartete den Meldungstext am Zeilenanfang.
- Der Parser entfernt jetzt ausschließlich einen führenden numerischen Zeitstempel und akzeptiert weiterhin Meldungen ohne Präfix. Neue Tests prüfen unveränderte Anmeldezeilen sowie neue TCP-Verbindungen vor der Authentifizierung.
- Der echte Linux-Verbindungstest entfernt den Zeitstempel nicht mehr vorab. Er prüft wieder zwei Clients mit demselben Benutzer, MQTT 5 und MQTT 3.1.1 sowie Rückgang auf null nach dem Trennen – diesmal mit unveränderten Brokerzeilen.
- Passwortdatei wird mit dem UID/GID des Mosquitto-Dienstbenutzers geschrieben. Test bestätigt Eigentümerschaftszuweisung, unveränderte Hashes und unveränderte Benutzerverwaltung. Rootgeschützte Einstellungs-/Benutzerdateien behalten ihre bisherige Behandlung.
- Keine Änderung von Topic-Regeln, Zielverbindungen oder Zugangsdaten. Die Installation und Live-Anzeige auf dem konkreten Pi sind nach dem Update zu bestätigen.

Der bisherige 0.1.2-Linuxtest hatte den Zeitstempel in seiner Journal-Testaufbereitung entfernt. Deshalb deckte er das reale Journalformat nicht vollständig ab; diese Lücke ist mit 0.1.3 geschlossen. Private Verbindungsdaten wurden nicht in den öffentlichen Bericht übernommen.

## Version 0.1.2 – verbundene Benutzer

27.12.2026: 53 erfolgreiche Python-Tests und ein erfolgreicher Node-Oberflächentest unter Linux. [Linux-Prüfung](https://github.com/rockbaer2007/ugso-mqtt-distributor/actions/runs/52101722924).

- 50 Unit-/HTTP-Tests, einschließlich mehrerer Clients je Benutzer, Wiederverwendung einer Quell-Portnummer, Begrenzung der angezeigten Client-Liste und Erhalt der korrekten Gesamtanzahl.
- Fehlende Protokolle oder fehlgeschlagene Diagnose melden unbekannt. Nicht mehr bestehende TCP-Verbindungen werden trotz alter Anmeldezeile nicht als verbunden gemeldet. Unvollständig zuordenbare Verbindungen erzeugen keine falsche definitive Offline-Aussage.
- Abfrage ausschließlich für die aktuelle systemd-Broker-Instanz; begrenzte Diagnoseausgabe und kurze Zwischenspeicherung.
- Neuer echter Linux-Test: eigener Mosquitto-Prozess, zwei Clients mit demselben Benutzer (MQTT 5 und MQTT 3.1.1), aktuelle `ss`-Socketdaten und echte Broker-Anmeldezeilen. Anzeige wird von zwei auf einen und anschließend null Clients geprüft. Die Journal-JSON-Hülle und die Instanz-ID werden im Test vorgegeben, ohne einen Systemdienst zu installieren.
- Bestehende echte Broker-, Discovery- und Rückkanaltests weiter erfolgreich.
- Node-Test: Live-Statuswechsel ohne Zurücksetzen ungespeicherter Server-/Zieleingaben; bei Verbindungsfehler keine stehenbleibende Online-Anzeige; Client-IDs werden als Text ausgegeben.
- Installer-/JavaScript-Syntax, Python-Kompilierung, Paketbau und Git-Prüfung erfolgreich.

Auf Windows sind 50 Python-Tests und der Node-Test erfolgreich, drei Linux-Integrationstests werden dort übersprungen. In der Linux-CI werden alle ausgeführt. Der tatsächliche Journalzugriff unter den systemd-Dienstbeschränkungen und die Anzeige am konkreten Raspberry Pi sind nach dem Update noch zu prüfen. Keine vorhandenen Geräte wurden geschaltet und keine Verbindung zu privaten HA-Systemen aufgebaut.

## Version 0.1.1 – ausgehende Clients und Discovery

27.12.2026: 41 erfolgreiche Tests unter Ubuntu 24.04 mit den Distributionspaketen für Mosquitto, Flask und Waitress. [Erfolgreicher Linux-Lauf](https://github.com/rockbaer2007/ugso-mqtt-distributor/actions/runs/52101064723).

- 39 Unit-/HTTP-Tests, darunter vier unabhängige Zielverbindungen, eigene Zugangsdaten, gleichbleibende Client-IDs und Erhalt der lokalen Benutzer.
- Zieländerungen mit leerem Passwort werden abgewiesen; unveränderte Zielzugänge bleiben bei leerem Passwortfeld erhalten. Kein Zielpasswort in der Status-Antwort.
- Discovery einschließende Wildcard-Filter werden bei Discovery aus abgewiesen, auch bei verschachtelten Präfixen. Gewählte Datenfilter und Protokollversion werden getrennt je Ziel erzeugt.
- Fehlgeschlagene Broker-Neustarts stellen alle Konfigurationsdateien einschließlich der Ziele wieder her.
- Echte isolierte MQTT-Prüfung mit zwei Benutzern: Daten in beide Richtungen, falsche/anonyme Anmeldung abgewiesen und Retain nach geordnetem Neustart erhalten.
- Drei echte isolierte Broker auf Loopback: ein Verteiler, ein Ziel mit MQTT 5 und Discovery an sowie ein Ziel mit MQTT 3.1.1 und Discovery aus. Testzustände erreichen beide Ziele, Discovery nur das freigegebene Ziel. Ein Testbefehl vom zweiten Ziel erreicht den Verteiler und das erste Ziel; Discovery vom zweiten Ziel gelangt nicht zurück in den Verteiler.
- Bash-/JavaScript-Syntax, Python-Kompilierung, Paketbau und Git-Diff-Prüfung erfolgreich.

Die Linux-Prüfung hat gezeigt, dass native Mosquitto-Brücken nicht über eine lokale Benutzer-ACL zuverlässig auf „alles außer Discovery“ eingeschränkt werden können. Der veröffentlichte Stand verwendet deshalb explizite Topic-Regeln und gibt keine solche pauschale Filtergarantie. Bei Discovery aus müssen alle gewünschten Datenbereiche angegeben werden.

Auf dem Windows-PC laufen 39 Tests erfolgreich; die zwei Linux-Integrationstests werden dort übersprungen. Die Linux-CI führt beide tatsächlich aus. Keine Testverbindung zu bestehenden MQTT-, HA- oder ioBroker-Systemen und keine echten Geräteschaltungen.

Noch offen: Zielzugänge und Topic-Auswahl auf dem konkreten Pi einrichten, Installer-/systemd-Upgrade unter Raspberry Pi OS prüfen und danach Empfang an den tatsächlichen Zielbrokern bestätigen. Ein erfolgreicher isolierter Test ersetzt diese Prüfung nicht.

## Erststand 0.1.0 (historisch)

Stand: 27.12.2026. Entwicklung auf Windows, ohne Zugriff auf Raspberry Pi, Home Assistant, vorhandene Broker oder Geräte.

### Lokal geprüft

- 23 erfolgreiche Python-Tests: erlaubte Netzwerkgrenzen, ungültige Ports, Eingabeprüfung, bestehende Hashes bei leerem Passwort erhalten, Konfigurationsbackup, Portkonflikt, Rücknahme nach fehlgeschlagenem Broker-Neustart, keine Hashes im Status, Aufräumen temporärer Passwortdateien auch bei Fehlern.
- HTTP-Tests: interne IP, Abweisung externer Absender trotz Forwarding-Header, falscher Host, Sitzungstoken und Origin, erlaubte Aktionsliste, Größenbegrenzung sowie Auslieferung von Oberfläche und Assets.
- Bash-Syntax des Installers und Deaktivierungsskripts; JavaScript-Syntax; Python-Kompilierung.
- Verpackung in ZIP und tar.gz ohne virtuelle Entwicklungsumgebung oder temporäre Dateien.

Systemkommandos und Broker-Neustarts sind in den lokalen Unit-Tests ersetzt. Diese Tests bestätigen keine tatsächliche Linux-Installation, keine Berechtigungen unter Linux und keine MQTT-Zustellung.

### Noch auf dem Pi zu prüfen

1. Erstinstallation auf der tatsächlichen Raspberry-Pi-OS-Version, systemd-Start und Dateirechte.
2. Echte MQTT-Integration: zwei Benutzer senden/empfangen in beide Richtungen; falsches Passwort und anonyme Verbindung werden abgelehnt; Retain bleibt nach geordnetem Neustart erhalten. Dafür liegt ein isolierter Linux-Test vor, hier mangels Linux-Laufzeit noch übersprungen.
3. Benutzer ändern/deaktivieren/entfernen, alte Clientverbindungen trennen und Wiederanmeldung prüfen.
4. Portkonflikt und Wiederherstellung bei echtem fehlerhaften Brokerstart.
5. Web-Portänderung, neue Adresse und Schutz gegen Zugriff außerhalb des freigegebenen Netzes.
6. Installer erneut ausführen: vorhandene Benutzer, Einstellungen und MQTT-Persistenz erhalten.
7. Geordneter Pi-Neustart und anschließende automatische Dienst-/Client-Wiederverbindung.
8. Erst danach echte Clients einzeln migrieren; vorhandene Installationen und Entitäts-IDs dabei gezielt erhalten.

Auf diesem PC stehen weder ein installierter WSL-Linuxbetrieb noch ein erreichbarer Docker-Linux-Daemon zur Verfügung. Beides wurde nicht installiert oder gestartet. Es wurden keine vorhandenen MQTT- oder HA-Einstellungen verändert.

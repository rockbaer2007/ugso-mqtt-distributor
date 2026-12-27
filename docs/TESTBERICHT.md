# Prüfbericht MQTT Verteiler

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

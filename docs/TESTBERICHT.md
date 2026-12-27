# Vorbereitungsprüfung 0.1.0

Stand: 27.12.2026. Entwicklung auf Windows, ohne Zugriff auf Raspberry Pi, Home Assistant, vorhandene Broker oder Geräte.

## Lokal geprüft

- 23 erfolgreiche Python-Tests: erlaubte Netzwerkgrenzen, ungültige Ports, Eingabeprüfung, bestehende Hashes bei leerem Passwort erhalten, Konfigurationsbackup, Portkonflikt, Rücknahme nach fehlgeschlagenem Broker-Neustart, keine Hashes im Status, Aufräumen temporärer Passwortdateien auch bei Fehlern.
- HTTP-Tests: interne IP, Abweisung externer Absender trotz Forwarding-Header, falscher Host, Sitzungstoken und Origin, erlaubte Aktionsliste, Größenbegrenzung sowie Auslieferung von Oberfläche und Assets.
- Bash-Syntax des Installers und Deaktivierungsskripts; JavaScript-Syntax; Python-Kompilierung.
- Verpackung in ZIP und tar.gz ohne virtuelle Entwicklungsumgebung oder temporäre Dateien.

Systemkommandos und Broker-Neustarts sind in den lokalen Unit-Tests ersetzt. Diese Tests bestätigen keine tatsächliche Linux-Installation, keine Berechtigungen unter Linux und keine MQTT-Zustellung.

## Noch auf dem Pi zu prüfen

1. Erstinstallation auf der tatsächlichen Raspberry-Pi-OS-Version, systemd-Start und Dateirechte.
2. Echte MQTT-Integration: zwei Benutzer senden/empfangen in beide Richtungen; falsches Passwort und anonyme Verbindung werden abgelehnt; Retain bleibt nach geordnetem Neustart erhalten. Dafür liegt ein isolierter Linux-Test vor, hier mangels Linux-Laufzeit noch übersprungen.
3. Benutzer ändern/deaktivieren/entfernen, alte Clientverbindungen trennen und Wiederanmeldung prüfen.
4. Portkonflikt und Wiederherstellung bei echtem fehlerhaften Brokerstart.
5. Web-Portänderung, neue Adresse und Schutz gegen Zugriff außerhalb des freigegebenen Netzes.
6. Installer erneut ausführen: vorhandene Benutzer, Einstellungen und MQTT-Persistenz erhalten.
7. Geordneter Pi-Neustart und anschließende automatische Dienst-/Client-Wiederverbindung.
8. Erst danach echte Clients einzeln migrieren; vorhandene Installationen und Entitäts-IDs dabei gezielt erhalten.

Auf diesem PC stehen weder ein installierter WSL-Linuxbetrieb noch ein erreichbarer Docker-Linux-Daemon zur Verfügung. Beides wurde nicht installiert oder gestartet. Es wurden keine vorhandenen MQTT- oder HA-Einstellungen verändert.

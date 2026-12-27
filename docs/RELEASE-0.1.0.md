# UGSo MQTT Verteiler 0.1.0

Vorbereiteter Erststand für Raspberry Pi 4 mit Raspberry Pi OS / Debian und systemd.

- Mosquitto mit eigenem Konfigurations- und Datenverzeichnis.
- Interne Webverwaltung ohne Anmeldung.
- Einstellbare MQTT-/Web-Ports und mehrere Benutzer mit eigenen Passwörtern.
- Volle Lese- und Schreibrechte für aktivierte MQTT-Benutzer.
- Konfigurationssicherungen vor Änderungen und Rücknahme bei fehlgeschlagenem Broker-Neustart.
- Linux-Installer und Skript zum Deaktivieren der eigenen Dienste unter Erhalt der Daten.

23 lokale Python-Tests und Syntaxprüfungen erfolgreich. Der zusätzliche Linux-Mosquitto-Test wurde auf dem Entwicklungs-PC übersprungen; die Installation und der tatsächliche Betrieb auf Raspberry Pi sind noch nicht abgenommen.

Die Webverwaltung ist für alle Geräte im freigegebenen internen Netz administrierbar. Der Erststand verwendet HTTP und MQTT-TCP ohne TLS. Nicht öffentlich freigeben.

Installationsanleitung: README.md. Vorhandene HA- und MQTT-Systeme wurden nicht verändert.

Downloads: tar.gz für Linux, ZIP und SHA256SUMS.txt zur Prüfung.

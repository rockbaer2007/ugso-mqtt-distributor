# UGSo MQTT Verteiler 0.1.1

- Bis zu 20 ausgehende MQTT-Zielverbindungen, also mindestens vier getrennt konfigurierbare Clients am Pi.
- Ziel-IP, Port, Benutzer und Passwort je Verbindung, eigene stabile Client-IDs.
- MQTT 3.1.1 oder MQTT 5 je Ausgang auswählbar.
- Daten-Topics in beide Richtungen, QoS 1; HA-Discovery separat zuschaltbar.
- Globale Filter, die Discovery einschließen, werden bei ausgeschalteter Discovery abgewiesen. Stattdessen explizite Datenbereiche wie `zigbee_garage/#`, `tele/#`, `stat/#` oder `cmnd/#` wählen.
- Bestehende lokale Benutzer und Servereinstellungen werden beim Update erhalten; Sicherung vor Änderungen und Installer-Update.
- Status-Antworten enthalten keine Zielpasswörter. Änderungen am Ziel erfordern erneute Passworteingabe.
- Paketinstallation wartet bis zu fünf Minuten auf eine belegte dpkg-Sperre.

41 Tests unter Linux erfolgreich, einschließlich echter isolierter Mosquitto-Verbindungen mit MQTT 3.1.1 und MQTT 5, Discovery-Trennung, Rückübertragung von Testbefehlen und Retain nach geordnetem Neustart. Keine Tests an vorhandenen Geräten oder HA-Systemen. Die Installation und Zielkonfiguration am konkreten Raspberry Pi sind noch zu prüfen.

Ausgangsverbindungen melden sich an einem MQTT-Broker an, nicht am HA-HTTP-Port oder einem reinen ioBroker-MQTT-Client. Mosquitto-Ziele werden empfohlen. Bereits am Ziel gespeicherte Discovery-Nachrichten werden nicht gelöscht. Die Auswahl der Datenbereiche ist für alle gewünschten Basis-Topics anzupassen.

Update: Archiv separat entpacken und `sudo bash install.sh` ausführen. Die internen TCP-Verbindungen verwenden noch kein TLS; keine öffentliche Freigabe.

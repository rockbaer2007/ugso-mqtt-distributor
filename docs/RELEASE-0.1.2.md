# UGSo MQTT Verteiler 0.1.2

- Benutzerliste mit eigener Live-Spalte neben dem Benutzernamen: verbunden, nicht verbunden oder unbekannt.
- Anzahl angemeldeter Clients, bis zu fünf Client-IDs und Quell-IP je Benutzer. Mehrere Clients mit einem Zugang werden getrennt erkannt.
- Zugang freigeschaltet und tatsächlich verbunden sind getrennte Zustände.
- Lesender Abgleich aktueller Broker-Protokolle mit bestehenden TCP-Verbindungen; alte Logeinträge alleine gelten nicht als online.
- Fehlende Diagnoseinformationen oder unterbrochene Webverbindung führen zu „Status unbekannt“. Bei unvollständiger Zuordnung wird eine bekannte Mindestanzahl angezeigt.
- Aktualisierung etwa alle fünf Sekunden, ohne Formularentwürfe zu überschreiben oder Geräte zu schalten.
- Enthält weiterhin bis zu 20 ausgehende MQTT-Ziele, MQTT 3.1.1 / 5 je Ziel und getrennte Discovery-Auswahl aus 0.1.1.

Update: Archiv separat entpacken und `sudo bash install.sh` ausführen. Bestehende Benutzer, Passwörter, Zielverbindungen und Einstellungen bleiben erhalten; Sicherung wird vorher erstellt. Der Installer ergänzt `iproute2` für die lesende Socketprüfung.

Die Live-Anzeige am konkreten Raspberry Pi ist nach dem Update zu prüfen. Ausgehende Broker-Verbindungen haben weiterhin ihre getrennten MQTT-Status-Topics.

Prüfungen: 53 Python-Tests und ein Node-Oberflächentest unter Linux erfolgreich, einschließlich echter MQTT-Clients, realer Socketdaten und der bestehenden Discovery-/Rückkanaltests. Keine vorhandenen Geräte oder HA-Systeme wurden angesprochen.

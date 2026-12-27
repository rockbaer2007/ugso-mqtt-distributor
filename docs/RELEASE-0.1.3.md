# UGSo MQTT Verteiler 0.1.3

- Behebt „Status unbekannt“ bei tatsächlich verbundenen Benutzern: Mosquitto setzt standardmäßig einen Unix-Zeitstempel vor die Anmeldezeile; dieser bleibt innerhalb der Journal-Nachricht erhalten und wird jetzt erkannt.
- Der Linux-Verbindungstest verwendet ab jetzt die unveränderten Broker-Logzeilen. Vorher wurde der Zeitstempel bereits in der Testaufbereitung entfernt.
- Tests für Zeitstempel mit/ohne Leerraum, Klartextzeilen und erneut verwendete Quell-Portnummern ergänzt. Die Socketprüfung bleibt aktiv; alte Protokolleinträge alleine sind kein Online-Nachweis.
- Behebt die Mosquitto-Warnung zur Eigentümerschaft von `/etc/ugso-mqtt-distributor/passwords`: Bei Installation und späteren Benutzeränderungen gehört diese Datei dem Mosquitto-Dienstbenutzer. Zugänge und Passwort-Hashes bleiben erhalten; die Benutzerverwaltung bleibt rootgeschützt.

Update: Archiv separat entpacken und `sudo bash install.sh` ausführen. Bestehende Benutzer, Passwörter, Zielverbindungen und Einstellungen bleiben erhalten; Sicherung wird vorher erstellt. Der normale Dienstneustart erfordert kurzzeitig die automatische Wiederverbindung der MQTT-Clients.

56 Python-Tests und ein Node-Oberflächentest unter Linux erfolgreich, einschließlich des korrigierten Tests mit unveränderten Broker-Logzeilen und echten MQTT-Clients. Anzeige und Eigentümerschaft auf dem konkreten Pi sind nach dem Update zu bestätigen.

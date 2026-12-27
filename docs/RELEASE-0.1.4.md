# UGSo MQTT Verteiler 0.1.4

- Echte Live-Verbindungsanzeige je MQTT-Ziel: verbunden nach bestätigtem MQTT-Aufbau, nicht verbunden, deaktiviert oder unbekannt.
- Ein dauerhafter lokaler Subscriber liest ausschließlich die eigenen Mosquitto-Brückenmeldungen. Ohne nachgewiesene lokale MQTT-Sitzung wird keine grüne Anzeige ausgegeben.
- Eigener interner Statuszugang; rootgeschützte Zugangsdaten, keine Passwörter in Prozessargumenten oder Status-Antworten. Bestehende sichtbare Benutzer und Zielzugänge bleiben erhalten.
- Daten-Topicfeld deutlicher als Filter für vorhandene Topics beschriftet. Ein Filter erzeugt keine Topics und benennt sie nicht um; # ist ein Filter-Platzhalter und kein Bestandteil gesendeter Topics.
- 65 Python-Tests und ein Node-Oberflächentest unter Linux erfolgreich, einschließlich echter MQTT-Brücken, bestätigter Verbindung und Rückgang auf nicht verbunden nach Abschalten eines Test-Zielbrokers.

Update: Archiv separat entpacken und `sudo bash install.sh` ausführen. Bestehende Benutzer, Passwörter, Zielverbindungen und Einstellungen bleiben erhalten; Sicherung wird vorher erstellt. Der normale Dienstneustart erfordert kurzzeitig die automatische Wiederverbindung der MQTT-Clients.

Topic-Auswahl, Anmeldung und Empfang am konkreten Ziel sind nach dem Update zu prüfen. Erfolgreicher MQTT-Aufbau bedeutet noch nicht, dass der gewählte Datenfilter Nachrichten findet. Es wurden keine vorhandenen Geräte oder privaten HA-Systeme getestet oder geschaltet.

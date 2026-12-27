# UGSo MQTT Verteiler 0.1.5

- MQTT-Benutzer können als ioBroker-Quelle mit konkretem Topic-Präfix konfiguriert werden. Bestehende Passwörter und volle Lese-/Schreibrechte bleiben erhalten.
- Erkannte skalare Werte und JSON-Felder sind einzeln für HA-Discovery auswählbar. Freigabe am Benutzer und Auswahl am Wert sind beide erforderlich; standardmäßig wird nichts veröffentlicht.
- Sensor, Binärsensor, Schalter und Zahleneingabe; Name, Einheit, Klassen, Payloads sowie Grenzen/Schritt je nach Typ. Steuerbare Entitäten benötigen ein ausdrücklich angegebenes Befehls-Topic im Quellbereich.
- Persistente Installations-/Werte-IDs, begrenzter Wertekatalog und Sicherung vor Änderungen. Abwählen entfernt nur eigene Discovery-Konfigurationen. Originale MQTT-Werte werden weder umbenannt noch geändert.
- Neue Abhängigkeit aus der Linux-Distribution: `python3-paho-mqtt`.

Archiv separat entpacken und `sudo bash install.sh` ausführen. Bestehende Einstellungen, Zugänge und Ziel-IDs werden erhalten und vorher gesichert. Broker-Clients verbinden sich nach dem kurzen Dienstneustart automatisch wieder.

Bedienung und Grenzen stehen in der [README](../README.md#iobroker-als-quelle-und-discovery-je-wert), tatsächliche Prüfergebnisse im [Prüfbericht](TESTBERICHT.md). Discovery-Konfiguration am Broker ist kein Ersatz für die abschließende Prüfung der Entitäten in der jeweiligen HA-Installation. Es werden keine Geräte geschaltet.

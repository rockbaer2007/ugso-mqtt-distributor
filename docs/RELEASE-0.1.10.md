# 0.1.10 — Fixed flow window / Feste Flow-Höhe

## Deutsch

Behebt die mit 0.1.9 beobachtete wachsende Zeichenfläche: Flow bleibt fest 440 Pixel hoch,
nur Fullscreen nutzt den Bildschirm. Die Nachrichtenliste scrollt separat. Freie Anordnung ohne
Bewegung erhält verteilte Startpositionen. Vorhandene Einstellungen bleiben erhalten.

Lokaler Chrome-Nachtest: 1.500 synthetische Topics, 100 längere Nachrichten, feste Höhe,
Fullscreen und Neuladen; fünf Node-Tests und MQTTUI-Smoke-Test erfolgreich. Pi-Installation ausstehend.

Nach Entpacken: `sudo bash scripts/update-mqttui-graphics.sh`. Sicherung vorab, nur MQTTUI-Neustart;
Broker und Zielprozesse werden nicht neu gestartet und ihre Prozess-IDs werden überprüft.

## English

Fixes the canvas growth observed with 0.1.9. Flow stays 440 pixels high; only Fullscreen expands
to the screen. Messages scroll separately. Free layout without physics receives distributed initial
positions. Existing preferences are preserved. Checked locally with 1,500 synthetic topics,
100 longer messages, fullscreen and reload; five Node tests and pinned MQTTUI smoke test pass.
Pi deployment remains pending. Extract and run `sudo bash scripts/update-mqttui-graphics.sh`:
backup first, only MQTTUI restarts, broker/target process IDs are verified unchanged.

## Français

Corrige l'agrandissement du canevas observé avec 0.1.9. Le graphe reste à 440 pixels ; seul
Fullscreen utilise l'écran. Les messages défilent séparément. La disposition libre sans mouvement
reçoit des positions réparties. Préférences conservées. Vérification locale : 1 500 topics synthétiques,
100 messages longs, plein écran et rechargement ; cinq tests Node et le test MQTTUI réussis.
Installation Pi en attente. Extraire puis exécuter `sudo bash scripts/update-mqttui-graphics.sh` :
sauvegarde préalable, seul MQTTUI redémarre, processus broker/destinations vérifiés inchangés.

## MQTTUI plugins

These are Python message-processing extensions, not device drivers. Upstream ships two examples:
[JSON formatter](https://github.com/terdia/mqttui/blob/main/mqttui/plugins/examples/json_formatter.py)
and [topic logger](https://github.com/terdia/mqttui/blob/main/mqttui/plugins/examples/topic_logger.py).
This update does not enable any plugin or publish device commands.

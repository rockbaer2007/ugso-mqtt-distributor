# 0.1.9 — MQTTUI graph settings

## Deutsch

- Feste Punktgrößen beheben das Anwachsen und Überdecken bei schnellen Meldungen.
- Grafik-Einstellungen: Punkt-/Brokergröße, Schrift, Abstand, Baum-/freie Anordnung,
  Topic-Bereich, Knotenlimit und abschaltbare Animation. Speicherung im Browser.
- Ein gemeinsamer Animationstimer und einmalige Initialisierung reduzieren unnötige Arbeit.
- Bestehende WebUI aktualisieren: `sudo bash scripts/update-mqttui-graphics.sh`.
  Sicherung vorab; nur MQTTUI startet neu. Broker-/Zielprozess-IDs und Konfiguration werden geprüft.
- Lokal geprüft: 95 Python-Tests, vier Node-Tests, MQTTUI-Smoke-Test und Chrome-Dialog einschließlich
  Speichern/Neuladen. Sechs Linux-Tests lokal übersprungen; Pi-Installation noch ausstehend.

## English

- Fixed node sizes prevent rapid messages from inflating nodes and obscuring labels.
- Graph settings cover node/broker size, font, spacing, tree/free layout, topic scope, node limit
  and optional animation. Preferences stay in the browser.
- One animation timer and a single initialization avoid redundant processing.
- Existing WebUI: `sudo bash scripts/update-mqttui-graphics.sh`. Backup first; only MQTTUI restarts.
  Broker/target process IDs and preserved configuration are checked afterwards.
- Local checks: 95 Python tests, four Node tests, pinned MQTTUI smoke test, Chrome dialog and reload
  persistence. Six Linux tests skipped locally; Pi deployment remains pending.

## Français

- Les tailles fixes empêchent les messages rapides de faire grossir les nœuds et de masquer les textes.
- Réglages du graphe : taille des nœuds/broker, police, espacement, disposition arborescente/libre,
  périmètre des topics, limite de nœuds et animation facultative. Préférences dans le navigateur.
- Un minuteur commun et une seule initialisation évitent les traitements superflus.
- WebUI existante : `sudo bash scripts/update-mqttui-graphics.sh`. Sauvegarde préalable ; seul MQTTUI
  redémarre. Les processus broker/destinations et la conservation des paramètres sont vérifiés.
- Vérifications locales : 95 tests Python, quatre tests Node, test MQTTUI et dialogue Chrome avec
  conservation après rechargement. Six tests Linux ignorés localement ; installation Pi en attente.

Upstream: [terdia/mqttui](https://github.com/terdia/mqttui), MIT, pinned source unchanged.

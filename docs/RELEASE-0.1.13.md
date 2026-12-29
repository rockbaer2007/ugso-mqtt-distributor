# 0.1.13 — JSON Formatter repair

## Deutsch

- JSON-Formatter-Ergebnisse (`transform`) als separate, gekennzeichnete Anzeige übernehmen.
  Originalnachricht, Historie, Topics und IDs unverändert; kein MQTT-Publish durch diesen Formatter.
- Plugin unter **Plugins → Enable/Disable**. Vorhandene Schalter und IDs erhalten, neuer Eintrag aus.
- Keine Python-Unterprozesse je Nachricht. Größenbegrenzungen und begrenzte Anzeige-Caches;
  ungültige oder zu tief verschachtelte Daten bleiben unformatiert.
- 100 Python-Prüfungen lokal erfolgreich, sechs Linux-Prüfungen lokal übersprungen; 15 Node-Prüfungen
  und MQTTUI-Integrationstest erfolgreich. Browser zeigt Formatter-Kennzeichnung; Enable/Disable geprüft.
- Update sichert vorab, startet nur die WebUI neu, testet auf dem Pi isoliert ohne MQTT und prüft
  danach eine reine Vorschau im laufenden Dienst sowie erhaltene Konfiguration/IDs/Prozesse.
  Tatsächliche Pi-Installation noch ausstehend.
- Entpacken und `sudo bash scripts/update-mqttui-graphics.sh` ausführen.

## English

- Consume JSON formatter `transform` results as labelled display metadata. Raw messages, history,
  topics and IDs unchanged. This formatter never publishes MQTT messages.
- **Plugins → Enable/Disable**. Preserve existing plugin IDs and switches; new entry defaults to off.
- No Python subprocess per message. Bounded input/output sizes and display caches; invalid or deeply
  nested input stays unformatted.
- 100 Python checks pass locally, six Linux checks skipped locally; 15 Node checks and pinned MQTTUI
  integration test pass. Local browser verifies formatter label and Enable/Disable.
- Updater backs up first, restarts only the UI, runs an isolated non-MQTT test on the Pi, then checks
  a pure live-service preview and preserved configuration, IDs and processes. Pi installation pending.
- Extract and run `sudo bash scripts/update-mqttui-graphics.sh`.

## Français

- Résultats `transform` utilisés comme métadonnées d'affichage avec indication du formateur.
  Message original, historique, topics et identifiants inchangés ; aucune publication MQTT du formateur.
- **Plugins → Enable/Disable**. Identifiants et interrupteurs conservés ; nouvelle entrée désactivée.
- Aucun sous-processus Python par message. Tailles et caches limités ; données invalides ou trop
  imbriquées non formatées.
- 100 tests Python locaux réussis, six tests Linux ignorés localement ; 15 tests Node et intégration
  MQTTUI réussis. Vérification Chrome de l'indication du formateur et d'Enable/Disable.
- Sauvegarde préalable, redémarrage de l'UI uniquement, test isolé sans MQTT sur le Pi puis aperçu pur
  du service actif et comparaison de configuration, identifiants et processus. Installation Pi en attente.
- Extraire puis exécuter `sudo bash scripts/update-mqttui-graphics.sh`.

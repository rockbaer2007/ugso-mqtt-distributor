# 0.1.11 — Device view and graph filters

## Deutsch

- **$SYS anzeigen** und **Discovery anzeigen** als Checkboxen direkt über der Grafik und im
  Einstellungsdialog. Beide standardmäßig aus; vorhandene Größen-/Layouteinstellungen bleiben erhalten.
- Discovery-Filter für `homeassistant/#` und `tasmota/discovery/#`. Normale `stat/#` und `tele/#`
  bleiben sichtbar. Ausgeblendete Topics werden weiter empfangen; MQTT-Weiterleitungen unverändert.
- Geräteansicht als Standard: Tasmota-Topics je Gerät zusammenfassen, Zigbee-Geräte über ihre
  Zigbee2MQTT-Instanz darstellen. Topic-Baum bleibt auswählbar. Datenwege aus Topics, keine Funknetzkarte
  oder Online-Prüfung. Unbekannte Formate sind ausdrücklich Topicgruppen.
- Feste 440-Pixel-Höhe erhalten. Acht Node-Prüfungen sowie lokaler Browser-Test inklusive
  Checkboxen, Speichern/Neuladen und Gerätepfad erfolgreich. Pi-Installation noch ausstehend.
- Nach Entpacken: `sudo bash scripts/update-mqttui-graphics.sh`. Vorher sichern; nur WebUI neu
  starten. Broker-/Zielprozess-IDs und Konfigurationserhalt werden anschließend geprüft.

## English

- **$SYS anzeigen** and **Discovery anzeigen** checkboxes above the graph and in settings, both
  off by default. Existing size/layout preferences preserved. Discovery covers `homeassistant/#`
  and `tasmota/discovery/#`. Regular `stat/#` and `tele/#` stay visible. Hidden topics are still
  received; forwarding and subscriptions are unchanged.
- Default device view merges Tasmota topics per device and groups Zigbee devices by Zigbee2MQTT
  instance. Topic tree remains available. Topic-derived data paths, not a radio map or online check.
  Unknown formats are labelled topic groups. Fixed 440-pixel height retained.
- Eight Node checks and local Chrome tests of toggles, reload persistence and device paths pass.
  Pi installation pending. Extract and run `sudo bash scripts/update-mqttui-graphics.sh` for backup
  and UI-only restart, followed by broker/target process and configuration checks.

## Français

- Cases **$SYS anzeigen** et **Discovery anzeigen** au-dessus du graphe et dans les paramètres,
  désactivées au départ. Préférences de taille/disposition conservées. Discovery concerne
  `homeassistant/#` et `tasmota/discovery/#` ; `stat/#` et `tele/#` restent visibles. Réception,
  abonnements et transferts MQTT inchangés.
- Vue appareils initiale : regroupement Tasmota par appareil et Zigbee par instance Zigbee2MQTT.
  Arborescence des topics toujours disponible. Chemins déduits des topics, pas de carte radio ni de
  vérification de disponibilité. Formats inconnus indiqués comme groupes de topics. Hauteur de 440 pixels.
- Huit tests Node et vérifications Chrome des cases, du rechargement et des chemins réussis.
  Installation Pi en attente. Extraire puis exécuter `sudo bash scripts/update-mqttui-graphics.sh` :
  sauvegarde, redémarrage de l'UI uniquement, contrôle des processus et de la configuration.

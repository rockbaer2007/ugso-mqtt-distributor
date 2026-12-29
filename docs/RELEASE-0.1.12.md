# 0.1.12 — Instance colours / Instanzfarben

## Deutsch

- Eigene Farbe je Instanz; zugehörige Geräte und Linien passend einfärben. Kompakte Legende.
- Farbzuordnung separat im Browser speichern: Neuladen, Filter und neue Instanzen verschieben
  bestehende Farben nicht. Geräteansicht und Topic-Baum verwenden dieselbe Zuordnung.
- Broker bleibt orange und sechseckig. Animation stellt die ursprüngliche Linienfarbe wieder her.
- Einstellungen, IDs, MQTT-Abonnements und Weiterleitungen bleiben erhalten; keine Gerätebefehle.
- Zwölf Node-Prüfungen und lokale Chrome-Prüfung mit vier Instanzen plus Tasmota-Format erfolgreich.
  Pi-Installation und Live-Sichtprüfung noch ausstehend.
- Nach Entpacken: `sudo bash scripts/update-mqttui-graphics.sh`. Vorher sichern, nur WebUI neu
  starten; Broker-/Zielprozess-IDs und Konfigurationserhalt anschließend prüfen.

## English

- A distinct colour per instance, shared by its devices and edges, with a compact legend.
- Store the colour map separately in the browser so reloads, filters and new instances preserve
  existing colours. Device and topic views use the same map. The broker remains an orange hexagon.
- Animation restores each edge's original colour. Existing preferences, IDs, subscriptions and
  forwarding are unchanged; no device commands sent.
- Twelve Node checks and local Chrome tests with four instances plus Tasmota-format pass.
  Pi deployment and live visual check pending. Extract and run
  `sudo bash scripts/update-mqttui-graphics.sh` for backup and UI-only restart, followed by
  broker/target process and configuration checks.

## Français

- Couleur propre à chaque instance, partagée par ses appareils et lignes, avec une légende compacte.
- Enregistrement séparé dans le navigateur : couleurs conservées après rechargement, filtrage et
  ajout d'instances. Même correspondance dans les vues appareils et topics. Broker en hexagone orange.
- L'animation rétablit la couleur d'origine des lignes. Préférences, identifiants, abonnements et
  transferts conservés ; aucune commande aux appareils.
- Douze tests Node et vérifications Chrome avec quatre instances et le format Tasmota réussis.
  Installation Pi et vérification visuelle réelle en attente. Extraire puis exécuter
  `sudo bash scripts/update-mqttui-graphics.sh` : sauvegarde, redémarrage de l'UI uniquement,
  contrôle des processus du broker/destinations et de la configuration.

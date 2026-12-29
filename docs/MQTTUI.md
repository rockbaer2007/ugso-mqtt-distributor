# MQTTUI extension / Erweiterung / Extension — 0.1.8

## Deutsch

Nach Entpacken des 0.1.8-Archivs: `sudo bash scripts/install-mqttui.sh`.
Der Installer erstellt vor Änderungen eine Programm- und Konfigurationssicherung.
Danach ist MQTTUI unter `http://PI-IP:8088/` und über **MQTT-WebUI** in der Verwaltung erreichbar.
Der bestehende Broker und die Weiterleitungen werden nicht neu gestartet. Nur Webdienste werden erneuert.
Bestehende Benutzer, Passwörter und Ziel-IDs bleiben erhalten; ein eigener MQTTUI-Zugang kommt hinzu.
Wie die bestehende Verwaltung ist die WebUI ohne zusätzliche Anmeldung ausschließlich im konfigurierten
LAN verfügbar. Alle Teilnehmer dieses Netzes können MQTTUI einschließlich ihrer Publish-/Regelfunktionen
nutzen. Keine Internetfreigabe einrichten. Installation und Abschlussprüfung veröffentlichen keine
Gerätebefehle und legen keine Regeln an. Nachrichten werden zunächst nicht auf Datenträger archiviert.
Bei der Prüfung nur Topics, Nachrichten und Verbindungsstatus ansehen; das Senden ist eine eigene Aktion.

Separater Dienst: `systemctl status ugso-mqttui`; Protokoll: `journalctl -u ugso-mqttui -n 40 --no-pager`.
Zusätzlich zu Verteiler-Backups `/etc/ugso-mqttui` und `/var/lib/ugso-mqttui` vertraulich sichern;
für eine konsistente Kopie der SQLite-Dateien nur `ugso-mqttui` kurz anhalten.

## English

Extract release 0.1.8 and run `sudo bash scripts/install-mqttui.sh`.
The installer backs up the program and configuration before making changes.
Open `http://PI-IP:8088/` or **MQTT-WebUI** in the distributor administration.
The existing broker and forwarding connections are not restarted; only web services are refreshed.
Existing users, passwords and target IDs are preserved. A dedicated MQTTUI account is added.
Like the existing administration, this integration needs no additional login inside the configured LAN.
Every participant in that network can use MQTTUI, including publishing and automation rules.
Do not expose it to the Internet. Installation and verification neither send device commands nor create
rules. Message persistence is initially disabled. Read topics and connection status for testing;
publishing is a separate user action. Keep `/etc/ugso-mqttui` and `/var/lib/ugso-mqttui` in private backups.
Stop only `ugso-mqttui` briefly when copying SQLite files consistently.

## Français

Extraire la version 0.1.8 puis exécuter `sudo bash scripts/install-mqttui.sh`.
Le programme et la configuration sont sauvegardés avant toute modification.
Ouvrir `http://IP-DU-PI:8088/` ou **MQTT-WebUI** dans l'administration du distributeur.
Le broker et les connexions de transfert existantes ne redémarrent pas ; seuls les services Web sont
actualisés. Les utilisateurs, mots de passe et identifiants des destinations sont conservés.
Un compte MQTT dédié à MQTTUI est ajouté. Comme l'administration existante, cette intégration est
accessible sans connexion supplémentaire uniquement dans le réseau local configuré. Tous ses participants
peuvent publier des messages et utiliser les règles de MQTTUI. Ne pas l'exposer à Internet.
L'installation et les vérifications n'envoient aucune commande aux appareils et ne créent aucune règle.
L'archivage des messages sur disque est désactivé au départ. Sauvegarder confidentiellement
`/etc/ugso-mqttui` et `/var/lib/ugso-mqttui` ; arrêter uniquement `ugso-mqttui` pendant une copie cohérente
des fichiers SQLite.

## Upstream

[MQTTUI by terdia](https://github.com/terdia/mqttui), MIT license, unchanged pinned revision
`ec08e99df1a3081957537bed1aca1e726b3eab51`.
Archive SHA-256: `30af4d67f13595a3083533d2f0f2e32010637a7a7470cd208a3ca3729ba102b4`.
The original license remains in the vendor directory. The UGSo wrapper adds a LAN/Host/Origin boundary
around HTTP and Socket.IO plus a server-side local session handoff. Frontend libraries may require
Internet access in the browser. The distributor settings export does not include MQTTUI's separate data.

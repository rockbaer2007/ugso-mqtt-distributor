# MQTTUI extension / Erweiterung / Extension — 0.1.10

## Deutsch

**Höhenkorrektur 0.1.10:** Das Flow-Fenster bleibt fest 440 Pixel hoch. Nur Fullscreen verwendet
die Bildschirmfläche. Die Nachrichtenliste scrollt separat. Die freie Anordnung erhält verteilte
Startpositionen, auch wenn die Bewegung ausgeschaltet ist. Bestehende Grafikeinstellungen bleiben erhalten.

**Grafik 0.1.9:** In Message Flow öffnet **Grafik-Einstellungen** die Auswahl für Punktgröße,
Brokergröße, Schriftgröße, Abstand, Baum-/freie Anordnung, Knotenlimit, Topic-Bereich und Animation.
Die Einstellungen werden nur in diesem Browser gespeichert. Standard: 9-Pixel-Punkte,
Baumansicht, 400 Knoten, Animation aus. Das Limit und der Topic-Bereich gelten nur für die Grafik;
MQTT-Empfang und Weiterleitung laufen vollständig weiter. Wiederholte Meldungen lassen Punkte
nicht mehr anwachsen; Animation verwendet höchstens einen gemeinsamen Rücksetztimer.
Die doppelte Initialisierung der ursprünglichen Oberfläche wird vermieden.
Für eine vorhandene WebUI nach Entpacken von 0.1.10:
`sudo bash scripts/update-mqttui-graphics.sh`. Vorher werden Programm, Konfiguration und UI-Daten
gesichert; nur der UI-Dienst startet neu. Broker- und Zielprozess-IDs werden anschließend geprüft.

Für eine Neuinstallation nach Entpacken des 0.1.10-Archivs: `sudo bash scripts/install-mqttui.sh`.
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

**Height fix 0.1.10:** The flow window stays 440 pixels high. Only Fullscreen uses the screen area.
The message list scrolls separately. Free layout starts with distributed positions even with physics
disabled. Existing graph preferences are preserved. Use the same graphics update script from 0.1.10.

**Graph 0.1.9:** **Grafik-Einstellungen** in Message Flow opens controls for node/broker size,
font size, spacing, tree/free layout, node limit, topic scope and animation. Preferences are stored
in this browser only. Defaults: 9-pixel nodes, tree layout, 400 nodes, animation off. The limit
and topic scope affect only the visualization; MQTT reception and forwarding remain complete.
Repeated messages no longer inflate nodes; animation uses at most one shared reset timer.
The original interface is initialized only once. To update an existing WebUI, extract 0.1.10 and run
`sudo bash scripts/update-mqttui-graphics.sh`. It backs up program, configuration and UI data,
restarts only the UI service, then checks that broker and target process IDs remain unchanged.

For a new installation, extract release 0.1.10 and run `sudo bash scripts/install-mqttui.sh`.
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

**Correction de hauteur 0.1.10 :** La fenêtre du graphe reste à 440 pixels. Seul Fullscreen utilise
la surface de l'écran. Les messages défilent séparément. La disposition libre répartit les positions
initiales même sans animation physique. Les préférences sont conservées. Utiliser le même script
de mise à jour graphique depuis l'archive 0.1.10.

**Graphe 0.1.9 :** **Grafik-Einstellungen** dans Message Flow permet de régler la taille des
nœuds et du broker, la police, l'espacement, la disposition arborescente/libre, la limite de nœuds,
le périmètre des topics et l'animation. Les préférences sont enregistrées dans ce navigateur.
Valeurs initiales : nœuds de 9 pixels, arborescence, 400 nœuds, animation désactivée. La limite et
le filtre concernent uniquement le graphe ; la réception et le transfert MQTT restent complets.
Les messages répétés ne font plus grossir les nœuds. L'animation utilise au plus un minuteur
commun et l'interface n'est initialisée qu'une seule fois. Pour une WebUI existante, extraire 0.1.10
puis lancer `sudo bash scripts/update-mqttui-graphics.sh`. Le programme, la configuration et les
données sont sauvegardés ; seul le service UI redémarre. Les identifiants des processus du broker
et des destinations sont ensuite vérifiés.

Pour une nouvelle installation, extraire la version 0.1.10 puis exécuter `sudo bash scripts/install-mqttui.sh`.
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

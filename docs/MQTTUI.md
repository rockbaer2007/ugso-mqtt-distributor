# MQTTUI extension / Erweiterung / Extension — 0.1.13

## Deutsch

**JSON Formatter 0.1.13:** Das bisher ungenutzte `transform`-Ergebnis wird als separate Anzeige
übernommen und mit `json_formatter` gekennzeichnet. Die originale Payload bleibt in Nachrichten,
Historie und MQTT unverändert. Der Formatter sendet keine MQTT-Nachrichten. Er läuft ohne einen
neuen Python-Unterprozess pro Nachricht. Eingaben über 64 KiB, Ausgaben über 256 KiB und ungültige
oder zu tief verschachtelte Daten bleiben unformatiert; der Anzeige-Cache ist begrenzt.
Der Eintrag erscheint unter **Plugins**. Bestehende IDs und Schalter werden erhalten; ein neuer
Eintrag ist deaktiviert. Aktivierung/Deaktivierung über **Enable/Disable**. Andere Plugins und Regeln
werden durch die Korrektur nicht umkonfiguriert.
Das Update-Skript sichert Programm, Konfiguration und UI-Daten. Es führt den isolierten Formatter-Test
auf dem Pi ohne MQTT-Verbindung aus und prüft anschließend eine reine JSON-Vorschau im laufenden
Webdienst. Vorhandene UI-Broker, Benutzer, Regeln, Plugins und IDs werden zusätzlich verglichen.
Aktualisierung aus **0.1.13** weiterhin über `sudo bash scripts/update-mqttui-graphics.sh`.

**Instanzfarben 0.1.12:** Jede Instanz erhält eine eigene Farbe. Zugehörige Geräte und Linien
verwenden dieselbe Farbe; die Legende nennt die Instanz. Farbzuordnungen werden separat im Browser
gespeichert und bleiben bei Neuladen, Filterwechseln und zusätzlichen Instanzen erhalten. Größen,
Ansicht, Filter und IDs werden nicht zurückgesetzt. Der zentrale Broker bleibt orange und sechseckig.
Tasmota-Format-Topics `tele`/`stat`/`cmnd` bleiben zusammengefasst. Eine Meldungsanimation stellt
anschließend die ursprüngliche Linienfarbe wieder her. Aktualisieren mit dem Skript aus dem aktuellen Archiv.

**Geräteansicht 0.1.11:** Standardmäßig zeigt die Grafik Geräte und MQTT-Datenwege zum Broker,
bei Zigbee über die jeweilige Zigbee2MQTT-Instanz. Tasmota-Topics `tele`, `stat` und `cmnd` desselben
Geräts werden zusammengefasst. Unbekannte Topicformate sind als Topicgruppen gekennzeichnet.
Die Zuordnung wird aus Topicpfaden abgeleitet und ist keine Zigbee-Funknetzkarte oder Online-Prüfung.
Der bisherige Topic-Baum bleibt unter **Ansicht** auswählbar.
Die Checkboxen **$SYS anzeigen** und **Discovery anzeigen** stehen über der Grafik sowie im Dialog.
Beide sind standardmäßig aus, auch bei vorhandenen Grafikeinstellungen ohne diese Optionen.
Discovery blendet `homeassistant/#` und `tasmota/discovery/#` aus; normale `stat/#`-/`tele/#`-Topics
bleiben sichtbar. Ausgeblendete Topics werden weiterhin empfangen und können wieder eingeblendet
werden. Einstellungen bleiben im bisherigen Browser-Speicher; MQTT-Konfigurationen werden nicht geändert.
Für die Aktualisierung das Grafik-Update aus dem aktuellen Archiv verwenden.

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
Für eine vorhandene WebUI nach Entpacken von 0.1.13:
`sudo bash scripts/update-mqttui-graphics.sh`. Vorher werden Programm, Konfiguration und UI-Daten
gesichert; nur der UI-Dienst startet neu. Broker- und Zielprozess-IDs werden anschließend geprüft.

Für eine Neuinstallation nach Entpacken des 0.1.13-Archivs: `sudo bash scripts/install-mqttui.sh`.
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

**JSON Formatter 0.1.13:** The previously unused `transform` result is consumed as separate display
metadata, labelled `json_formatter`. Original payloads stay unchanged in messages, history and MQTT.
This formatter never publishes MQTT messages and avoids spawning Python for each message. Inputs over
64 KiB, outputs over 256 KiB and invalid or excessively nested data stay unformatted; the display cache
is bounded. Existing plugin IDs and switches are preserved; a new entry defaults to disabled.
Use **Plugins → Enable/Disable**. Other plugins and rules are not reconfigured.
The updater backs up program, configuration and UI data, runs an isolated formatter test without MQTT
on the Pi, then checks a pure JSON preview on the running UI service. Existing UI broker, user, rule
and plugin settings and IDs are compared. Extract **0.1.13** and run the existing graphics updater.

**Instance colours 0.1.12:** Each instance receives its own colour, shared by its devices and edges.
A legend names the instances. A separate browser colour map survives reloads, filters and new
instances. Existing size, view, filter settings and IDs are preserved. The central broker stays an
orange hexagon. Tasmota-format `tele`/`stat`/`cmnd` topics remain grouped. Animation restores the
original edge colour afterwards. Use the graphics updater from the current release.

**Device view 0.1.11:** The default view groups devices and topic-derived MQTT data paths to the
broker, with Zigbee devices below their Zigbee2MQTT instance. Tasmota `tele`, `stat` and `cmnd` topics
are merged per device. Unknown formats are labelled topic groups. This is neither a Zigbee radio map
nor an online-status check. The topic tree remains selectable under **Ansicht**.
**$SYS anzeigen** and **Discovery anzeigen** checkboxes appear above the graph and in settings.
Both default to off, including when older preferences do not contain these options. Discovery covers
`homeassistant/#` and `tasmota/discovery/#`; ordinary `stat/#` and `tele/#` stay visible. Hidden topics
are still received. Existing preferences remain stored in the browser; subscriptions and forwarding
configuration are unchanged. Use the graphics updater from the current release.

**Height fix 0.1.10:** The flow window stays 440 pixels high. Only Fullscreen uses the screen area.
The message list scrolls separately. Free layout starts with distributed positions even with physics
disabled. Existing graph preferences are preserved. Use the graphics update script from the current release.

**Graph 0.1.9:** **Grafik-Einstellungen** in Message Flow opens controls for node/broker size,
font size, spacing, tree/free layout, node limit, topic scope and animation. Preferences are stored
in this browser only. Defaults: 9-pixel nodes, tree layout, 400 nodes, animation off. The limit
and topic scope affect only the visualization; MQTT reception and forwarding remain complete.
Repeated messages no longer inflate nodes; animation uses at most one shared reset timer.
The original interface is initialized only once. To update an existing WebUI, extract 0.1.13 and run
`sudo bash scripts/update-mqttui-graphics.sh`. It backs up program, configuration and UI data,
restarts only the UI service, then checks that broker and target process IDs remain unchanged.

For a new installation, extract release 0.1.13 and run `sudo bash scripts/install-mqttui.sh`.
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

**JSON Formatter 0.1.13 :** Le résultat `transform` est désormais utilisé comme métadonnée
d'affichage, avec l'indication `json_formatter`. La payload originale reste inchangée dans les messages,
l'historique et MQTT. Aucune publication MQTT par ce formateur et aucun sous-processus Python par
message. Entrées dépassant 64 Kio, sorties dépassant 256 Kio et données invalides ou trop imbriquées
non formatées ; cache limité. Identifiants et interrupteurs existants conservés, nouvelle entrée
désactivée au départ. Utiliser **Plugins → Enable/Disable**. Autres plugins et règles non reconfigurés.
Le script sauvegarde programme, configuration et données, exécute sur le Pi un test isolé sans MQTT,
puis vérifie un aperçu JSON pur sur le service Web actif. Paramètres et identifiants des brokers,
utilisateurs, règles et plugins existants comparés. Extraire **0.1.13** puis lancer le script graphique.

**Couleurs par instance 0.1.12 :** Chaque instance reçoit une couleur propre, partagée par ses
appareils et ses lignes. Une légende nomme les instances. Les couleurs sont enregistrées séparément
dans le navigateur et conservées après rechargement, filtrage ou ajout d'instances. Tailles, vue,
filtres et identifiants existants sont conservés. Le broker central reste un hexagone orange.
Les topics Tasmota `tele`/`stat`/`cmnd` restent regroupés. L'animation rétablit ensuite la couleur
d'origine des lignes. Utiliser le script graphique de la version actuelle.

**Vue appareils 0.1.11 :** La vue initiale regroupe les appareils et les chemins MQTT déduits des
topics vers le broker, avec les appareils Zigbee sous leur instance Zigbee2MQTT. Les topics Tasmota
`tele`, `stat` et `cmnd` sont regroupés par appareil. Les formats inconnus sont indiqués comme groupes
de topics. Ce n'est ni une carte radio Zigbee ni une vérification de disponibilité. L'arborescence
des topics reste accessible sous **Ansicht**. Les cases **$SYS anzeigen** et **Discovery anzeigen**
sont disponibles au-dessus du graphe et dans les paramètres. Elles sont désactivées au départ,
y compris avec d'anciennes préférences. Discovery concerne `homeassistant/#` et `tasmota/discovery/#` ;
les topics ordinaires `stat/#` et `tele/#` restent visibles. Les topics masqués sont toujours reçus.
Préférences existantes conservées ; abonnements et transferts inchangés. Utiliser le script graphique
de la version actuelle.

**Correction de hauteur 0.1.10 :** La fenêtre du graphe reste à 440 pixels. Seul Fullscreen utilise
la surface de l'écran. Les messages défilent séparément. La disposition libre répartit les positions
initiales même sans animation physique. Les préférences sont conservées. Utiliser le même script
de mise à jour graphique depuis l'archive actuelle.

**Graphe 0.1.9 :** **Grafik-Einstellungen** dans Message Flow permet de régler la taille des
nœuds et du broker, la police, l'espacement, la disposition arborescente/libre, la limite de nœuds,
le périmètre des topics et l'animation. Les préférences sont enregistrées dans ce navigateur.
Valeurs initiales : nœuds de 9 pixels, arborescence, 400 nœuds, animation désactivée. La limite et
le filtre concernent uniquement le graphe ; la réception et le transfert MQTT restent complets.
Les messages répétés ne font plus grossir les nœuds. L'animation utilise au plus un minuteur
commun et l'interface n'est initialisée qu'une seule fois. Pour une WebUI existante, extraire 0.1.13
puis lancer `sudo bash scripts/update-mqttui-graphics.sh`. Le programme, la configuration et les
données sont sauvegardés ; seul le service UI redémarre. Les identifiants des processus du broker
et des destinations sont ensuite vérifiés.

Pour une nouvelle installation, extraire la version 0.1.13 puis exécuter `sudo bash scripts/install-mqttui.sh`.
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

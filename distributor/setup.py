"""First-install initialization; subsequent runs never reset saved values."""
import argparse
import grp
import os
import pwd
from .config import BASE, atomic, read_settings, validate
from .controller import Controller


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--bind')
    parser.add_argument('--network')
    parser.add_argument('--mqtt-port', type=int, default=1883)
    parser.add_argument('--web-port', type=int, default=8080)
    args = parser.parse_args()
    existing = BASE / 'settings.json'
    if existing.exists():
        settings = read_settings()
        required = ('users.json', 'passwords', 'mosquitto.conf')
        if not all((BASE / file).is_file() for file in required):
            raise SystemExit('Unvollständige bestehende Konfiguration; Sicherung manuell prüfen.')
        manager = Controller(gid=grp.getgrnam('mosquitto').gr_gid, uid=pwd.getpwnam('mosquitto').pw_uid)
        # Installer already archived the old configuration. Preserve every account and target.
        manager.ensure_status_identity()
        manager.write(settings, manager.users(), manager.bridges())
        manager.discovery.flush()
        print(f"Vorhandene Konfiguration erhalten: http://{settings['bind']}:{settings['web_port']}/")
        return
    if any((BASE / file).exists() for file in ('users.json', 'passwords', 'mosquitto.conf')):
        raise SystemExit('Teilkonfiguration gefunden; keine vorhandenen Dateien überschrieben.')
    if not args.bind or not args.network:
        raise SystemExit('Erstinstallation benötigt --bind und --network.')
    settings = validate({'name': 'UGSo MQTT Verteiler', 'bind': args.bind, 'network': args.network,
                         'mqtt_port': args.mqtt_port, 'web_port': args.web_port})
    manager = Controller(gid=grp.getgrnam('mosquitto').gr_gid, uid=pwd.getpwnam('mosquitto').pw_uid)
    for port in (settings['mqtt_port'], settings['web_port']):
        manager.port_available(settings['bind'], port)
    BASE.mkdir(mode=0o755, parents=True, exist_ok=True)
    os.chmod(BASE, 0o755)
    manager.write(settings, {})
    manager.discovery.flush()
    manager.ensure_status_identity()
    manager.write(settings, {})
    print(f"Konfiguration erstellt: http://{settings['bind']}:{settings['web_port']}/")


if __name__ == '__main__':
    main()

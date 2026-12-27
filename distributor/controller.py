"""Privileged fixed-action Unix socket service. Never listens on TCP."""
import copy
import datetime
import json
import os
import re
import secrets
import socket
import socketserver
import struct
import subprocess
import tarfile
import tempfile
import threading
import time
from pathlib import Path

from .config import BASE, DATA, SOCKET, atomic, bridge, password, read_settings, render, username, validate
from .connections import ConnectionMonitor, user_connection
from .bridge_status import BridgeStatusMonitor
from .discovery import DiscoveryEngine, source_settings, validate_source, check_sources

BROKER = 'ugso-mqtt-broker.service'
WEB = 'ugso-mqtt-web.service'
FILES = ('settings.json', 'users.json', 'passwords', 'mosquitto.conf', 'bridges.json', 'status.json', 'status-client/mosquitto_sub', 'discovery.json')
MAX_MESSAGE = 8 * 1024 * 1024


def run(args):
    result = subprocess.run(args, capture_output=True, timeout=30, check=False)
    if result.returncode:
        # Do not expose subprocess output: it may contain submitted credentials.
        raise RuntimeError('Systemaktion fehlgeschlagen. Dienstprotokoll lokal prüfen.')
    return result.stdout.decode('utf-8', errors='replace')


class Controller:
    def __init__(self, base=BASE, backup=Path('/var/backups/ugso-mqtt-distributor'), gid=None, uid=None):
        self.base, self.backup_dir, self.gid = Path(base), Path(backup), gid
        self.uid = uid
        self.lock = threading.Lock()
        self.web_restart_pending = False
        self.monitor = ConnectionMonitor()
        self.bridge_monitor = BridgeStatusMonitor(self.base)
        self.discovery = DiscoveryEngine(self.base)

    def start_discovery(self):
        identity = json.loads((self.base / 'status.json').read_text(encoding='utf-8'))
        self.discovery.start(read_settings(self.base), self.users(), identity)

    def users(self):
        return json.loads((self.base / 'users.json').read_text(encoding='utf-8'))

    def bridges(self):
        path = self.base / 'bridges.json'
        return json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}

    def ensure_status_identity(self):
        path = self.base / 'status.json'
        if path.exists():
            return
        token = secrets.token_hex(12)
        name, secret = 'ugso_status_' + token, secrets.token_hex(32)
        if name in self.users():
            raise ValueError('Interne Status-ID kollidiert. Bitte erneut versuchen.')
        identity = {'username': name, 'password': secret, 'hash': self.hash_password(name, secret),
                    'client_id': 'ugso-status-' + token}
        atomic(path, json.dumps(identity) + '\n')

    def backup(self):
        self.discovery.flush()
        self.backup_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        stamp = datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
        destination = self.backup_dir / f'config-{stamp}.tar.gz'
        fd = os.open(destination, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        with os.fdopen(fd, 'wb') as stream, tarfile.open(fileobj=stream, mode='w:gz') as archive:
            for name in FILES:
                if (self.base / name).is_file():
                    archive.add(self.base / name, arcname=name, recursive=False)
        return destination.name

    def hash_password(self, user, secret):
        username(user)
        password(secret)
        fd, name = tempfile.mkstemp(prefix='.credential-', dir=self.base)
        try:
            os.chmod(name, 0o600)
            with os.fdopen(fd, 'w', encoding='utf-8', newline='\n') as stream:
                stream.write(f'{user}:{secret}\n')
            run(['/usr/bin/mosquitto_passwd', '-U', name])
            line = Path(name).read_text(encoding='utf-8').strip()
            prefix, hashed = line.split(':', 1)
            if prefix != user or not hashed.startswith('$') or '\n' in hashed:
                raise RuntimeError('Passwortdatei konnte nicht erzeugt werden.')
            return hashed
        finally:
            Path(name).unlink(missing_ok=True)

    def write(self, settings, users, bridges=None):
        bridges = self.bridges() if bridges is None else bridges
        config = render(settings, self.base, bridges=bridges)
        atomic(self.base / 'settings.json', json.dumps(settings, ensure_ascii=False, indent=2) + '\n', 0o644)
        atomic(self.base / 'users.json', json.dumps(users, indent=2) + '\n')
        atomic(self.base / 'bridges.json', json.dumps(bridges, ensure_ascii=False, indent=2) + '\n')
        lines = [f'{username(name)}:{entry["hash"]}\n' for name, entry in sorted(users.items()) if entry['enabled']]
        if (self.base / 'status.json').exists():
            identity = json.loads((self.base / 'status.json').read_text(encoding='utf-8'))
            lines += [f"{identity['username']}:{identity['hash']}\n"]
            directory = self.base / 'status-client'
            directory.mkdir(mode=0o700, exist_ok=True)
            os.chmod(directory, 0o700)
            atomic(directory / 'mosquitto_sub', f"-u {identity['username']}\n-P {identity['password']}\n")
        atomic(self.base / 'passwords', ''.join(lines), 0o640, self.gid, uid=self.uid)
        atomic(self.base / 'mosquitto.conf', config, 0o640, self.gid)

    def port_available(self, address, port):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
            probe.bind((address, port))

    def restart_broker(self, settings):
        run(['/usr/bin/systemctl', 'restart', BROKER])
        for _ in range(25):
            try:
                run(['/usr/bin/systemctl', 'is-active', '--quiet', BROKER])
                with socket.create_connection((settings['bind'], settings['mqtt_port']), timeout=0.3):
                    return
            except (OSError, RuntimeError):
                time.sleep(0.2)
        raise RuntimeError('MQTT-Dienst ist nicht bereit.')

    def restart_web(self):
        try:
            run(['/usr/bin/systemctl', 'restart', WEB])
        finally:
            self.web_restart_pending = False

    def apply(self, settings, users, bridges=None):
        check_sources(users)
        running = self.discovery.runtime
        self.monitor.invalidate()
        old_settings, old_users, old_bridges = read_settings(self.base), self.users(), self.bridges()
        bridges = old_bridges if bridges is None else bridges
        render(settings, self.base, bridges=bridges)
        for key in ('mqtt_port', 'web_port'):
            if settings[key] != old_settings[key]:
                try:
                    self.port_available(settings['bind'], settings[key])
                except OSError as exc:
                    raise ValueError('Der gewünschte Port ist belegt oder nicht verfügbar.') from exc
        saved = self.backup()
        if running:
            self.discovery.close()
        self.bridge_monitor.close()
        try:
            self.write(settings, users, bridges)
            self.restart_broker(settings)
        except Exception as exc:
            self.write(old_settings, old_users, old_bridges)
            try:
                self.restart_broker(old_settings)
                if running:
                    self.start_discovery()
            except Exception:
                raise RuntimeError('Änderung zurückgenommen; MQTT-Dienst bitte lokal prüfen.') from exc
            raise RuntimeError('Änderung zurückgenommen; bisherige Konfiguration wieder aktiv.') from exc
        self.monitor.invalidate()
        self.discovery.configure(users)
        if running:
            self.start_discovery()
        result = {'backup': saved, 'message': 'Gespeichert. MQTT-Clients verbinden sich neu.'}
        if settings['web_port'] != old_settings['web_port']:
            self.web_restart_pending = True
            timer = threading.Timer(3, self.restart_web)
            timer.daemon = True
            timer.start()
            result['redirect'] = f"http://{settings['bind']}:{settings['web_port']}/"
        return result

    def dispatch(self, message):
        if not isinstance(message, dict):
            raise ValueError('Ungültige Anfrage.')
        with self.lock:
            action = message.get('action')
            if action == 'state':
                settings = read_settings(self.base)
                try:
                    run(['/usr/bin/systemctl', 'is-active', '--quiet', BROKER])
                    active = True
                except RuntimeError:
                    active = False
                connections = self.monitor.snapshot(settings, active)
                bridges = self.bridges()
                targets = self.bridge_monitor.snapshot(settings, connections, bridges, active)
                return {'settings': settings, 'active': active,
                        'connections': {k: v for k, v in connections.items() if k not in ('users', 'invocation')},
                        'users': [{'name': k, 'enabled': v['enabled'], **source_settings(v), **user_connection(k, connections)} for k, v in sorted(self.users().items())],
                        'discovery': self.discovery.snapshot(),
                        'bridges': [{'id': key, **{k: v for k, v in value.items() if k != 'password'},
                                     **targets[key], 'password_set': bool(value.get('password'))} for key, value in sorted(bridges.items())]}
            if action == 'backup':
                return {'backup': self.backup(), 'message': 'Konfigurationssicherung erstellt.'}
            if self.web_restart_pending:
                raise ValueError('Webdienst startet neu. Bitte kurz warten.')
            settings, users = read_settings(self.base), copy.deepcopy(self.users())
            if action == 'discovery_save':
                saved = self.backup()
                self.discovery.save(message.get('id'), message.get('settings'))
                return {'backup': saved, 'message': 'Wert gespeichert. Discovery wird bei aktivierter Freigabe veröffentlicht.'}
            if action == 'settings':
                candidate = validate(message.get('settings'))
                if any(candidate[k] != settings[k] for k in ('bind', 'network')):
                    raise ValueError('Netzwerkgrenze wird nur lokal am Pi geändert.')
                return self.apply(candidate, users)
            if action == 'user_save':
                name = username(message.get('name'))
                if (self.base / 'status.json').exists():
                    identity = json.loads((self.base / 'status.json').read_text(encoding='utf-8'))
                    if name == identity['username']:
                        raise ValueError('Dieser interne Benutzer ist für die Statusanzeige reserviert.')
                if name not in users and len(users) >= 100:
                    raise ValueError('Höchstens 100 MQTT-Zugänge werden unterstützt.')
                enabled = message.get('enabled')
                if type(enabled) is not bool:
                    raise ValueError('Aktivierungsstatus fehlt.')
                secret = message.get('password', '')
                if not isinstance(secret, str):
                    raise ValueError('Ungültiges Passwort.')
                if not secret and name not in users:
                    raise ValueError('Für neue Benutzer ist ein Passwort erforderlich.')
                hashed = self.hash_password(name, secret) if secret else users[name]['hash']
                source = validate_source({**source_settings(users.get(name, {})), **{key: message[key] for key in
                    ('source_type', 'topic_prefix', 'discovery_enabled', 'discovery_prefix') if key in message}})
                entry = {**users.get(name, {}), 'hash': hashed, 'enabled': enabled}
                if any(key in message for key in ('source_type', 'topic_prefix', 'discovery_enabled', 'discovery_prefix')):
                    entry.update(source)
                users[name] = entry
                return self.apply(settings, users)
            if action in ('bridge_save', 'bridge_delete'):
                bridges = copy.deepcopy(self.bridges())
                ident = message.get('id', '')
                if not isinstance(ident, str) or (ident and not re.fullmatch(r'[a-f0-9]{24}', ident)):
                    raise ValueError('Ungültige Ziel-ID.')
                if ident and ident not in bridges:
                    raise ValueError('Ziel nicht vorhanden.')
                if action == 'bridge_delete':
                    if not ident:
                        raise ValueError('Ziel-ID fehlt.')
                    del bridges[ident]
                else:
                    if not ident and len(bridges) >= 20:
                        raise ValueError('Höchstens 20 MQTT-Ziele werden unterstützt.')
                    value = bridge(message.get('bridge'))
                    if any(key != ident and other['host'] == value['host'] and other['port'] == value['port'] for key, other in bridges.items()):
                        raise ValueError('Dieser Zielbroker ist bereits eingetragen.')
                    old = bridges.get(ident)
                    secret = message.get('password', '')
                    if not isinstance(secret, str):
                        raise ValueError('Ungültiges Zielpasswort.')
                    if secret and (not 1 <= len(secret) <= 256 or any(ord(c) < 32 for c in secret) or secret != secret.strip()):
                        raise ValueError('Zielpasswort: höchstens 256 Zeichen, ohne Steuerzeichen oder Leerraum am Anfang/Ende.')
                    if not secret and (not old or value['host'] != old['host'] or value['port'] != old['port'] or value['username'] != old['username']):
                        raise ValueError('Für neue oder geänderte Zugangsdaten das Zielpasswort erneut eingeben.')
                    if not ident:
                        ident = secrets.token_hex(12)
                    bridges[ident] = {**value, 'password': secret or old['password']}
                return self.apply(settings, users, bridges)
            if action == 'user_delete':
                name = username(message.get('name'))
                if name not in users:
                    raise ValueError('Benutzer nicht vorhanden.')
                del users[name]
                return self.apply(settings, users)
            raise ValueError('Unbekannte Aktion.')


def rpc(message):
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
        client.settimeout(60)
        client.connect(SOCKET)
        client.sendall(json.dumps(message).encode('utf-8') + b'\n')
        reply = client.makefile('rb').readline(MAX_MESSAGE + 1)
        if len(reply) > MAX_MESSAGE or not reply.endswith(b'\n'):
            raise RuntimeError('Ungültige Antwort vom Verwaltungsdienst.')
        result = json.loads(reply)
        if not result.get('ok'):
            raise ValueError(result.get('error', 'Verwaltungsdienst nicht verfügbar.'))
        return result['data']


def main():
    import grp
    import pwd
    web_uid = pwd.getpwnam('ugso-mqtt').pw_uid
    web_gid = grp.getgrnam('ugso-mqtt').gr_gid
    broker_gid = grp.getgrnam('mosquitto').gr_gid
    manager = Controller(gid=broker_gid, uid=pwd.getpwnam('mosquitto').pw_uid)
    manager.start_discovery()

    class Handler(socketserver.StreamRequestHandler):
        def handle(self):
            self.connection.settimeout(65)
            _, uid, _ = struct.unpack('3i', self.connection.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
            if uid not in (0, web_uid):
                return
            try:
                line = self.rfile.readline(MAX_MESSAGE + 1)
                if len(line) > MAX_MESSAGE or not line.endswith(b'\n'):
                    raise ValueError('Anfrage zu groß.')
                response = {'ok': True, 'data': manager.dispatch(json.loads(line))}
            except (ValueError, RuntimeError) as exc:
                response = {'ok': False, 'error': str(exc)}
            except Exception:
                response = {'ok': False, 'error': 'Verwaltungsaktion fehlgeschlagen. Lokal prüfen.'}
            self.wfile.write(json.dumps(response).encode('utf-8') + b'\n')

    Path(SOCKET).unlink(missing_ok=True)
    with socketserver.UnixStreamServer(SOCKET, Handler) as server:
        os.chown(SOCKET, 0, web_gid)
        os.chmod(SOCKET, 0o660)
        try:
            server.serve_forever()
        finally:
            manager.bridge_monitor.close()
            manager.discovery.close()


if __name__ == '__main__':
    main()

"""Privileged fixed-action Unix socket service. Never listens on TCP."""
import copy
import datetime
import hashlib
import hmac
import ipaddress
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
from .transfer import canonical, changes, discovery_config, export_config, import_config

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
        self.transfer_key = secrets.token_bytes(32)

    def start_discovery(self):
        identity = json.loads((self.base / 'status.json').read_text(encoding='utf-8'))
        self.discovery.start(read_settings(self.base), self.users(), identity)

    def target_unit(self, ident):
        if not re.fullmatch(r'[a-f0-9]{24}', ident):
            raise ValueError('Ungültige Ziel-ID.')
        return f'ugso-mqtt-target@{ident}.service'

    def restart_target(self, ident):
        run(['/usr/bin/systemctl', 'restart', self.target_unit(ident)])

    def stop_target(self, ident):
        run(['/usr/bin/systemctl', 'stop', self.target_unit(ident)])

    def start_targets(self):
        for ident, entry in self.bridges().items():
            if entry['enabled']:
                run(['/usr/bin/systemctl', 'start', self.target_unit(ident)])

    def reconcile_targets(self, old, new, core_changed=False):
        for ident in sorted(set(old) | set(new)):
            previous, candidate = old.get(ident), new.get(ident)
            if not candidate or not candidate['enabled']:
                if previous and previous['enabled']:
                    self.stop_target(ident)
                continue
            # A label change alone does not interrupt an MQTT session.
            def runtime(entry):
                if not entry:
                    return None
                return {**{k: v for k, v in entry.items() if k != 'name'},
                        'zigbee_safe': entry.get('zigbee_safe', True)}
            if core_changed or runtime(previous) != runtime(candidate):
                self.restart_target(ident)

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
            for path in sorted((self.base / 'targets').glob('*.json')):
                if re.fullmatch(r'[a-f0-9]{24}\.json', path.name) and not path.is_symlink():
                    archive.add(path, arcname='targets/' + path.name, recursive=False)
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
        # The central broker has no outgoing connections. Each target has its own service.
        config = render(settings, self.base)
        for ident, entry in bridges.items():
            self.target_unit(ident)
            bridge({k: v for k, v in entry.items() if k != 'password'})
            if entry['host'] == settings['bind'] and entry['port'] == settings['mqtt_port']:
                raise ValueError('Der Verteiler darf nicht mit sich selbst verbunden werden.')
        if bridges:
            self.ensure_status_identity()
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
        directory = self.base / 'targets'
        directory.mkdir(mode=0o750, exist_ok=True)
        os.chmod(directory, 0o750)
        if self.gid is not None:
            os.chown(directory, 0, self.gid)
        if bridges:
            identity = json.loads((self.base / 'status.json').read_text(encoding='utf-8'))
            for ident, entry in bridges.items():
                public = bridge({k: v for k, v in entry.items() if k != 'password'})
                candidate = {**public, 'password': entry['password'], 'local_host': settings['bind'],
                             'local_port': settings['mqtt_port'], 'local_user': identity['username'],
                             'local_password': identity['password']}
                content = json.dumps(candidate, ensure_ascii=False, indent=2) + '\n'
                path = directory / (ident + '.json')
                if not path.exists() or path.read_text(encoding='utf-8') != content:
                    atomic(path, content, 0o640, self.gid)
        for path in directory.glob('*.json'):
            if re.fullmatch(r'[a-f0-9]{24}\.json', path.name) and path.stem not in bridges:
                path.unlink()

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

    def reload_broker(self):
        run(['/usr/bin/systemctl', 'reload', BROKER])
        run(['/usr/bin/systemctl', 'is-active', '--quiet', BROKER])

    def revoke_users(self, names, settings):
        """Only close sockets positively attributed to the changed MQTT users."""
        for attempt in range(3):
            self.monitor.invalidate()
            inventory = self.monitor.snapshot(settings)
            if not inventory['available'] or not inventory['complete']:
                if attempt < 2:
                    time.sleep(0.2)
                    continue
                raise RuntimeError('Clientzuordnung unvollständig; Zugang nicht geändert. Später erneut versuchen.')
            clients = [client for name in names for client in inventory['users'].get(name, [])]
            if not clients:
                return
            if len(clients) > 500:
                raise RuntimeError('Zu viele Verbindungen für die gezielte Trennung; Zugang nicht geändert.')
            for client in clients:
                address = str(ipaddress.IPv4Address(client['address']))
                port = client['port']
                if type(port) is not int or not 1 <= port <= 65535:
                    raise ValueError('Ungültiger Client-Port.')
                selector = (f'( src {settings["bind"]} and sport = :{settings["mqtt_port"]}'
                            f' and dst {address} and dport = :{port} )')
                run(['/usr/bin/ss', '-K', '-4', '-t', 'state', 'established', selector])
            time.sleep(0.1)
        self.monitor.invalidate()
        remaining = self.monitor.snapshot(settings)
        if not remaining['available'] or not remaining['complete'] or any(remaining['users'].get(name) for name in names):
            raise RuntimeError('Gezielte Client-Trennung nicht bestätigt; Zugang wird zurückgestellt.')

    def apply(self, settings, users, bridges=None, discovery=None):
        check_sources(users)
        running = self.discovery.runtime
        self.monitor.invalidate()
        old_settings, old_users, old_bridges = read_settings(self.base), self.users(), self.bridges()
        old_discovery = copy.deepcopy(self.discovery.doc)
        bridges = old_bridges if bridges is None else bridges
        render(settings, self.base)
        for ident, entry in bridges.items():
            self.target_unit(ident)
            bridge({k: v for k, v in entry.items() if k != 'password'})
            if entry['host'] == settings['bind'] and entry['port'] == settings['mqtt_port']:
                raise ValueError('Der Verteiler darf nicht mit sich selbst verbunden werden.')
        for key in ('mqtt_port', 'web_port'):
            if settings[key] != old_settings[key]:
                try:
                    self.port_available(settings['bind'], settings[key])
                except OSError as exc:
                    raise ValueError('Der gewünschte Port ist belegt oder nicht verfügbar.') from exc
        saved = self.backup()
        core_changed = any(settings[k] != old_settings[k] for k in ('bind', 'mqtt_port'))
        auth = lambda entries: {name: (entry['hash'], entry['enabled']) for name, entry in entries.items()}
        auth_changed = auth(users) != auth(old_users)
        revoked = {name for name, entry in old_users.items() if entry['enabled'] and
                   (name not in users or not users[name]['enabled'] or users[name]['hash'] != entry['hash'])}
        if running and core_changed:
            self.discovery.close()
        if core_changed:
            self.bridge_monitor.close()
        try:
            if discovery is not None:
                self.discovery.doc = copy.deepcopy(discovery)
                self.discovery.dirty = True
                self.discovery.flush()
            self.write(settings, users, bridges)
            if core_changed:
                self.restart_broker(settings)
            elif auth_changed:
                self.reload_broker()
                if revoked:
                    self.revoke_users(revoked, settings)
            self.reconcile_targets(old_bridges, bridges, core_changed)
        except Exception as exc:
            if discovery is not None:
                self.discovery.doc = old_discovery
                self.discovery.dirty = True
                self.discovery.flush()
            self.write(old_settings, old_users, old_bridges)
            try:
                if core_changed:
                    self.restart_broker(old_settings)
                elif auth_changed:
                    self.reload_broker()
                self.reconcile_targets(bridges, old_bridges, core_changed)
                if running and core_changed:
                    self.start_discovery()
            except Exception:
                raise RuntimeError('Änderung zurückgenommen; MQTT-Dienst bitte lokal prüfen.') from exc
            raise RuntimeError('Änderung zurückgenommen; bisherige Konfiguration wieder aktiv.') from exc
        self.monitor.invalidate()
        self.discovery.configure(users)
        self.discovery.wake.set()
        if running and core_changed:
            self.start_discovery()
        result = {'backup': saved, 'message': 'Gespeichert. ' + ('MQTT-Port geändert; Clients verbinden sich neu.' if core_changed
                  else 'Zentrale MQTT-Verbindungen bleiben bestehen; nur betroffene Zugänge/Ziele werden aktualisiert.')}
        if settings['web_port'] != old_settings['web_port']:
            self.web_restart_pending = True
            timer = threading.Timer(3, self.restart_web)
            timer.daemon = True
            timer.start()
            result['redirect'] = f"http://{settings['bind']}:{settings['web_port']}/"
        return result

    def current_config(self):
        return {'settings': read_settings(self.base), 'users': self.users(), 'bridges': self.bridges(),
                'discovery': copy.deepcopy(self.discovery.doc)}

    def transfer_token(self, current, candidate):
        def stable(value):
            return {**value, 'discovery': discovery_config(value['discovery'])}
        data = canonical([stable(current), stable(candidate)]).encode('utf-8')
        return hmac.new(self.transfer_key, data, hashlib.sha256).hexdigest()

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
            if action == 'config_export':
                with self.discovery.lock:
                    current = self.current_config()
                    return export_config(**current)
            if self.web_restart_pending:
                raise ValueError('Webdienst startet neu. Bitte kurz warten.')
            if action in ('import_preview', 'config_import'):
                with self.discovery.lock:
                    current = self.current_config()
                    candidate = import_config(message.get('document'), current)
                    identity_path = self.base / 'status.json'
                    if identity_path.exists() and json.loads(identity_path.read_text())['username'] in candidate['users']:
                        raise ValueError('Reservierter interner Benutzer darf nicht importiert werden.')
                    token = self.transfer_token(current, candidate)
                    if action == 'import_preview':
                        return {'preview': changes(current, candidate), 'token': token,
                                'message': 'Zusätzliche vorhandene Einträge bleiben erhalten. Netzwerkgrenze bleibt unverändert.'}
                    submitted = message.get('token')
                    if not isinstance(submitted, str) or not hmac.compare_digest(token, submitted):
                        raise ValueError('Konfiguration geändert oder Vorschau abgelaufen. Import erneut prüfen.')
                return self.apply(candidate['settings'], candidate['users'], candidate['bridges'], candidate['discovery'])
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
    manager.start_targets()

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

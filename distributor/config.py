"""Strict shared configuration validation and broker rendering."""
import ipaddress
import json
import os
import re
import tempfile
from pathlib import Path

BASE = Path('/etc/ugso-mqtt-distributor')
DATA = Path('/var/lib/ugso-mqtt-distributor')
SOCKET = '/run/ugso-mqtt-distributor/control.sock'
PRIVATE = tuple(ipaddress.ip_network(n) for n in ('10.0.0.0/8', '172.16.0.0/12', '192.168.0.0/16'))


def validate(value):
    if not isinstance(value, dict) or set(value) != {'name', 'bind', 'network', 'mqtt_port', 'web_port'}:
        raise ValueError('Ungültige Servereinstellungen.')
    result = dict(value)
    name = value['name']
    if not isinstance(name, str) or not 1 <= len(name.strip()) <= 80 or any(ord(c) < 32 for c in name):
        raise ValueError('Servername: 1–80 Zeichen.')
    address = ipaddress.IPv4Address(value['bind'])
    network = ipaddress.IPv4Network(value['network'], strict=True)
    if not any(address in n and network.subnet_of(n) for n in PRIVATE) or address not in network:
        raise ValueError('Eine private IPv4-Adresse und ihr internes Netz angeben.')
    if address in (network.network_address, network.broadcast_address):
        raise ValueError('Keine Netz- oder Broadcast-Adresse verwenden.')
    for key in ('mqtt_port', 'web_port'):
        if type(value[key]) is not int or not 1024 <= value[key] <= 65535:
            raise ValueError('Ports müssen zwischen 1024 und 65535 liegen.')
    if value['mqtt_port'] == value['web_port']:
        raise ValueError('MQTT- und Web-Port müssen verschieden sein.')
    result.update(name=name.strip(), bind=str(address), network=str(network))
    return result


def username(value):
    if not isinstance(value, str) or not re.fullmatch(r'[A-Za-z0-9._-]{1,64}', value):
        raise ValueError('Benutzername: 1–64 Buchstaben, Ziffern, Punkt, Unterstrich oder Bindestrich.')
    return value


def bridge(value):
    keys = {'name', 'host', 'port', 'username', 'enabled', 'discovery', 'discovery_prefix', 'protocol', 'topics'}
    if not isinstance(value, dict) or not keys <= set(value) or set(value) - keys - {'zigbee_safe'}:
        raise ValueError('Ungültige Zieleinstellungen.')
    result = dict(value)
    result['zigbee_safe'] = value.get('zigbee_safe', True)
    if type(result['zigbee_safe']) is not bool:
        raise ValueError('Zigbee2MQTT-Rückweg muss ein Wahrheitswert sein.')
    if not isinstance(value['name'], str) or not 1 <= len(value['name'].strip()) <= 80 or any(ord(c) < 32 for c in value['name']):
        raise ValueError('Zielname: 1–80 Zeichen.')
    try:
        address = ipaddress.IPv4Address(value['host'])
    except (ValueError, TypeError) as exc:
        raise ValueError('Für das Ziel eine private IPv4-Adresse angeben.') from exc
    if not any(address in net for net in PRIVATE):
        raise ValueError('MQTT-Ziele müssen im privaten IPv4-Netz liegen.')
    if type(value['port']) is not int or not 1 <= value['port'] <= 65535:
        raise ValueError('Ziel-Port: 1–65535.')
    username(value['username'])
    if any(type(value[key]) is not bool for key in ('enabled', 'discovery')):
        raise ValueError('Aktivierungsstatus und Discovery-Auswahl fehlen.')
    prefix = value['discovery_prefix']
    if not isinstance(prefix, str) or not re.fullmatch(r'[A-Za-z0-9._-]+(?:/[A-Za-z0-9._-]+)*', prefix) or len(prefix) > 128:
        raise ValueError('Discovery-Präfix ohne Platzhalter, Leerzeichen oder abschließenden Schrägstrich angeben.')
    if value['protocol'] not in ('mqttv311', 'mqttv50'):
        raise ValueError('MQTT 3.1.1 oder MQTT 5 auswählen.')
    topics = value['topics']
    if not isinstance(topics, list) or not 1 <= len(topics) <= 40:
        raise ValueError('1–40 Daten-Topics angeben, je eines pro Zeile.')
    for topic in topics:
        if not isinstance(topic, str) or not 1 <= len(topic) <= 256 or any(c.isspace() or ord(c) < 33 or c in '\\"' for c in topic):
            raise ValueError('Topics ohne Leerraum, Anführungszeichen oder Steuerzeichen angeben.')
        parts = topic.split('/')
        if any(('+' in part and part != '+') or ('#' in part and (part != '#' or index != len(parts)-1)) for index, part in enumerate(parts)):
            raise ValueError('Ungültiger MQTT-Topicfilter.')
        if not value['discovery'] and overlaps_discovery(topic, prefix):
            raise ValueError('Discovery aus: konkrete Daten-Topics wie zigbee2mqtt/# angeben. Ein globaler Filter würde Discovery einschließen.')
    result.update(name=value['name'].strip(), host=str(address))
    result['topics'] = list(dict.fromkeys(topics))
    return result


def overlaps_discovery(topic, prefix):
    parts, root = topic.split('/'), prefix.split('/')
    for index, level in enumerate(root):
        if index >= len(parts):
            return False
        if parts[index] == '#':
            return True
        if parts[index] not in ('+', level):
            return False
    return True


def password(value):
    if not isinstance(value, str) or not 8 <= len(value) <= 256 or any(c in value for c in '\r\n\x00'):
        raise ValueError('Passwort: 8–256 Zeichen ohne Zeilenumbruch.')
    return value


def atomic(path, content, mode=0o600, gid=None, uid=None):
    path = Path(path)
    fd, temp = tempfile.mkstemp(prefix='.pending-', dir=path.parent)
    try:
        os.chmod(temp, mode)
        if gid is not None or uid is not None:
            os.chown(temp, 0 if uid is None else uid, -1 if gid is None else gid)
        with os.fdopen(fd, 'w', encoding='utf-8', newline='\n') as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, path)
        if os.name == 'posix':
            parent_fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(parent_fd)
            finally:
                os.close(parent_fd)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


def read_settings(base=BASE):
    return validate(json.loads((base / 'settings.json').read_text(encoding='utf-8')))


def render(settings, base=BASE, data=DATA, bridges=None):
    settings = validate(settings)
    lines = [
        '# Managed by UGSo MQTT Verteiler. Do not edit while services run.',
        f"listener {settings['mqtt_port']} {settings['bind']}",
        'allow_anonymous false',
        f'password_file {base}/passwords',
        'persistence true',
        f'persistence_location {data}/broker/',
        'autosave_interval 60',
        'log_dest stderr',
        'log_type error', 'log_type warning', 'log_type notice',
        'connection_messages true',
        'max_packet_size 1048576',
        'max_queued_messages 1000',
        ''
    ]
    for ident, entry in sorted((bridges or {}).items()):
        public = bridge({key: entry[key] for key in ('name', 'host', 'port', 'username', 'enabled', 'discovery', 'discovery_prefix', 'protocol', 'topics')})
        if not re.fullmatch(r'[a-f0-9]{24}', ident):
            raise ValueError('Ungültige Ziel-ID.')
        if public['host'] == settings['bind'] and public['port'] == settings['mqtt_port']:
            raise ValueError('Der Verteiler darf nicht mit sich selbst verbunden werden.')
        if not public['enabled']:
            continue
        lines += [
            f'connection ugso_{ident}',
            f"address {public['host']}:{public['port']}",
            f'remote_clientid ugso-{ident}',
            f'local_clientid ugso-local-{ident}',
            f"remote_username {public['username']}",
            f"remote_password {entry['password']}",
            f"bridge_protocol_version {public['protocol']}",
            'try_private true',
            'cleansession true',
            'start_type automatic',
            'restart_timeout 5 30',
            'notifications true',
            'notifications_local_only true',
            f'notification_topic ugso/distributor/bridges/{ident}/state',
        ]
        topics = public['topics']
        if '#' in topics:
            topics = ['#']
        elif public['discovery']:
            topics = list(dict.fromkeys([*topics, public['discovery_prefix'] + '/#']))
        lines += [f'topic {topic} both 1' for topic in topics] + ['']
    return '\n'.join(lines)

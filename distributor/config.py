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


def password(value):
    if not isinstance(value, str) or not 8 <= len(value) <= 256 or any(c in value for c in '\r\n\x00'):
        raise ValueError('Passwort: 8–256 Zeichen ohne Zeilenumbruch.')
    return value


def atomic(path, content, mode=0o600, gid=None):
    path = Path(path)
    fd, temp = tempfile.mkstemp(prefix='.pending-', dir=path.parent)
    try:
        os.chmod(temp, mode)
        if gid is not None:
            os.chown(temp, 0, gid)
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


def render(settings, base=BASE, data=DATA):
    settings = validate(settings)
    return '\n'.join([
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
    ])

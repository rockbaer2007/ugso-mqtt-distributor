"""Read-only connection inventory: current broker journal plus live TCP sockets."""
import datetime
import ipaddress
import json
import re
import subprocess
import threading
import time

BROKER = 'ugso-mqtt-broker.service'
CONNECTED = re.compile(r"^New client connected from (\d+\.\d+\.\d+\.\d+):(\d+) as (.+) \(p\d+, c[01], k\d+(?:, u'([^']+)')?\)\.$")
OPENED = re.compile(r'^New connection from (\d+\.\d+\.\d+\.\d+):(\d+) on port \d+\.$')
LOG_TIMESTAMP = re.compile(r'^\d{1,20}(?:\.\d+)?:[ \t]*')


def bounded_command(args, limit=2 * 1024 * 1024):
    process = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    timer = threading.Timer(8, process.kill)
    timer.daemon = True
    timer.start()
    try:
        output = process.stdout.read(limit + 1)
        if len(output) > limit:
            raise RuntimeError('Diagnoseausgabe zu groß.')
        if process.wait(timeout=2):
            raise RuntimeError('Diagnose nicht verfügbar.')
        return output.decode('utf-8', errors='replace')
    finally:
        timer.cancel()
        if process.poll() is None:
            process.kill()
        process.wait(timeout=3)
        process.stdout.close()


def tcp_peers(output, address, port):
    peers = set()
    for line in output.splitlines():
        parts = line.split()
        if not parts:
            continue
        if len(parts) != 4:
            raise ValueError('Unbekanntes Socketformat.')
        local_address, local_port = parts[2].rsplit(':', 1)
        peer_address, peer_port = parts[3].rsplit(':', 1)
        if local_address == address and int(local_port) == port:
            ipaddress.IPv4Address(peer_address)
            peers.add((peer_address, int(peer_port)))
    return peers


def connected_users(journal, peers):
    observed = {}
    for line in journal.splitlines():
        try:
            message = json.loads(line).get('MESSAGE')
        except (ValueError, AttributeError):
            continue
        if not isinstance(message, str):
            continue
        # stderr messages retain Mosquitto's own Unix timestamp inside journald MESSAGE.
        # Accept both the standard timestamped form and plain messages.
        message = LOG_TIMESTAMP.sub('', message, count=1)
        opening = OPENED.fullmatch(message)
        if opening:
            address, port = opening.groups()
            observed.pop((address, int(port)), None)
        match = CONNECTED.fullmatch(message)
        if match:
            address, port, client, user = match.groups()
            observed[(address, int(port))] = {'client_id': client[:200], 'address': address, 'port': int(port), 'user': user}
    users = {}
    unmatched = 0
    for peer in peers:
        item = observed.get(peer)
        if item is None or item['user'] is None:
            unmatched += 1
            continue
        users.setdefault(item['user'], []).append({key: value for key, value in item.items() if key != 'user'})
    for clients in users.values():
        clients.sort(key=lambda item: (item['client_id'], item['address'], item['port']))
    return users, unmatched


class ConnectionMonitor:
    def __init__(self, command=bounded_command, clock=time.monotonic):
        self.command, self.clock = command, clock
        self.cached = None
        self.key = None
        self.updated = 0

    def invalidate(self):
        self.cached = None

    def snapshot(self, settings, active=True):
        key = (settings['bind'], settings['mqtt_port'], active)
        if self.cached is not None and key == self.key and self.clock() - self.updated < 4:
            return self.cached
        result = {'available': True, 'complete': True, 'users': {}, 'unattributed': 0,
                  'updated_at': datetime.datetime.now(datetime.timezone.utc).isoformat()}
        try:
            if active:
                invocation = self.command(['/usr/bin/systemctl', 'show', BROKER, '--property=InvocationID', '--value']).strip()
                if not re.fullmatch(r'[a-f0-9]{32}', invocation):
                    raise ValueError('Keine aktive Broker-Instanz.')
                result['invocation'] = invocation
                journal = self.command(['/usr/bin/journalctl', '--no-pager', '--output=json', '--output-fields=MESSAGE',
                                        '-n', '5000', f'_SYSTEMD_INVOCATION_ID={invocation}'])
                sockets = self.command(['/usr/bin/ss', '-H', '-4', '-nt', 'state', 'established',
                                        f'( sport = :{settings["mqtt_port"]} )'])
                peers = tcp_peers(sockets, settings['bind'], settings['mqtt_port'])
                result['users'], result['unattributed'] = connected_users(journal, peers)
                result['complete'] = result['unattributed'] == 0
        except (OSError, RuntimeError, ValueError, subprocess.SubprocessError):
            result.update(available=False, complete=False, users={})
        self.cached, self.key, self.updated = result, key, self.clock()
        return result


def user_connection(name, snapshot):
    clients = snapshot['users'].get(name, [])
    if not snapshot['available']:
        status = 'unknown'
    elif clients:
        status = 'connected'
    elif snapshot['complete']:
        status = 'disconnected'
    else:
        status = 'unknown'
    return {'connection_status': status, 'connection_count': len(clients), 'clients': clients[:5],
            'clients_truncated': len(clients) > 5,
            'connection_count_complete': snapshot['available'] and snapshot['complete']}

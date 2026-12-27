"""Passive, persistent subscription to Mosquitto's own bridge notifications."""
import json
import os
import re
import subprocess
import threading
from pathlib import Path

TOPIC = re.compile(r'^ugso/distributor/bridges/([a-f0-9]{24})/state ([01])\r?\n$')


class BridgeStatusMonitor:
    def __init__(self, base):
        self.base = Path(base)
        self.process = None
        self.key = None
        self.values = {}
        self.lock = threading.Lock()

    def close(self):
        with self.lock:
            process = self.process
            self.process = None
            self.values = {}
            self.key = None
        if process and process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=2)

    def _read(self, process):
        try:
            while True:
                line = process.stdout.readline(512)
                if not line:
                    return
                if len(line) >= 512:
                    process.terminate()
                    return
                match = TOPIC.fullmatch(line.decode('ascii', errors='replace'))
                if match:
                    ident, value = match.groups()
                    with self.lock:
                        if self.process is process:
                            self.values[ident] = value
        finally:
            process.stdout.close()
            with self.lock:
                if self.process is process:
                    self.values = {}

    def ensure(self, settings, invocation, identity):
        key = (settings['bind'], settings['mqtt_port'], invocation)
        with self.lock:
            if self.key == key and self.process and self.process.poll() is None:
                return
        self.close()
        env = dict(os.environ, XDG_CONFIG_HOME=str(self.base / 'status-client'))
        # Credentials come from a root-private Mosquitto client config, never argv.
        args = ['/usr/bin/mosquitto_sub', '-h', settings['bind'], '-p', str(settings['mqtt_port']),
                '-i', identity['client_id'], '-V', 'mqttv5', '-q', '1',
                '-t', 'ugso/distributor/bridges/+/state', '-v']
        process = subprocess.Popen(args, env=env, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        with self.lock:
            self.process, self.key = process, key
        threading.Thread(target=self._read, args=(process,), daemon=True).start()

    def snapshot(self, settings, inventory, bridges, active):
        result = {key: {'connection_status': 'disabled' if not entry['enabled'] else 'unknown'}
                  for key, entry in bridges.items()}
        if not active:
            self.close()
            return {key: {'connection_status': 'disconnected' if entry['enabled'] else 'disabled'} for key, entry in bridges.items()}
        if not any(entry['enabled'] for entry in bridges.values()):
            self.close()
            return result
        try:
            identity = json.loads((self.base / 'status.json').read_text(encoding='utf-8'))
            invocation = inventory.get('invocation')
            if not inventory['available'] or not invocation or not (self.base / 'status-client' / 'mosquitto_sub').is_file():
                return result
            self.ensure(settings, invocation, identity)
            # A running child alone isn't proof of an authenticated local MQTT session.
            clients = inventory['users'].get(identity['username'], [])
            if not any(client['client_id'] == identity['client_id'] for client in clients):
                return result
            with self.lock:
                values = dict(self.values) if self.process and self.process.poll() is None else {}
            for key, entry in bridges.items():
                if entry['enabled'] and key in values:
                    result[key]['connection_status'] = 'connected' if values[key] == '1' else 'disconnected'
        except (OSError, ValueError, KeyError, subprocess.SubprocessError):
            return result
        return result

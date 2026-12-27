"""Three disposable loopback brokers: real discovery filtering and return path."""
import os
import json
import shutil
import socket
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

from distributor.config import render
from distributor.bridge_status import BridgeStatusMonitor
from test_linux_broker import AVAILABLE


@unittest.skipUnless(AVAILABLE, 'Linux with Mosquitto tools required')
class BridgeIntegrationTests(unittest.TestCase):
    def test_outgoing_clients_return_commands_and_per_target_discovery(self):
        import pwd
        processes = []
        logs = []
        monitor = None
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            sockets = [socket.socket() for _ in range(3)]
            try:
                for probe in sockets:
                    probe.bind(('127.0.0.1', 0))
                ports = [probe.getsockname()[1] for probe in sockets]
            finally:
                for probe in sockets:
                    probe.close()
            current_user = pwd.getpwuid(os.geteuid()).pw_name

            def hashed(path, entries):
                path.write_text(''.join(f'{user}:{secret}\n' for user, secret in entries.items()))
                path.chmod(0o600)
                subprocess.run(['mosquitto_passwd', '-U', str(path)], capture_output=True, check=True)
                return dict(line.split(':', 1) for line in path.read_text().splitlines())

            def start(config, port):
                stream = open(config.parent / 'test.log', 'wb')
                logs.append(stream)
                process = subprocess.Popen(['mosquitto', '-c', str(config)], stdout=stream, stderr=stream)
                processes.append(process)
                for _ in range(50):
                    if process.poll() is not None:
                        raise AssertionError((config.parent / 'test.log').read_text())
                    try:
                        with socket.create_connection(('127.0.0.1', port), 0.1):
                            return
                    except OSError:
                        time.sleep(0.1)
                raise AssertionError('Isolated broker did not start')

            def client(tool, index, topic, *extra):
                # Disposable credentials only. No user system is contacted.
                return subprocess.run([tool, '-h', '127.0.0.1', '-p', str(ports[index]), '-u', f'user{index}',
                                       '-P', f'dummy-password-{index}', '-t', topic, *extra],
                                      capture_output=True, timeout=12)

            def read(index, topic, expected):
                result = client('mosquitto_sub', index, topic, '-C', '1', '-W', '5')
                self.assertEqual(result.returncode, 0, result.stderr.decode())
                self.assertEqual(result.stdout.strip(), expected)

            try:
                for index in (1, 2):
                    folder = root / str(index)
                    folder.mkdir()
                    hashed(folder / 'passwords', {f'user{index}': f'dummy-password-{index}'})
                    config = folder / 'mosquitto.conf'
                    config.write_text(f'listener {ports[index]} 127.0.0.1\nuser {current_user}\n'
                                      f'allow_anonymous false\npassword_file {folder}/passwords\n')
                    start(config, ports[index])
                hub = root / 'hub'
                hub.mkdir()
                (hub / 'data' / 'broker').mkdir(parents=True)
                identifiers = ['a' * 24, 'b' * 24]
                entries = {'user0': 'dummy-password-0'}
                hashes = hashed(hub / 'passwords', entries)
                targets = {key: {'name': f'Target {index}', 'host': '192.168.10.197', 'port': ports[index],
                                'username': f'user{index}', 'password': f'dummy-password-{index}',
                                'enabled': True, 'discovery': index == 1, 'discovery_prefix': 'homeassistant',
                                'topics': ['ugso-test/#'], 'protocol': 'mqttv50' if index == 1 else 'mqttv311'}
                           for index, key in enumerate(identifiers, 1)}
                settings = {'name': 'Isolated test', 'bind': '192.168.10.8', 'network': '192.168.10.0/24',
                            'mqtt_port': ports[0], 'web_port': 8080 if ports[0] != 8080 else 8081}
                config_text = render(settings, hub, hub / 'data', targets)
                # Production validation deliberately rejects loopback destinations. Replace only
                # generated fixture addresses to keep this integration test on loopback.
                config_text = config_text.replace(f"listener {ports[0]} 192.168.10.8", f"listener {ports[0]} 127.0.0.1")
                config_text = config_text.replace('address 192.168.10.197:', 'address 127.0.0.1:')
                config = hub / 'mosquitto.conf'
                config.write_text(config_text + f'\nuser {current_user}\n')
                start(config, ports[0])
                (hub / 'status-client').mkdir(mode=0o700)
                (hub / 'status.json').write_text(json.dumps({'username': 'user0', 'client_id': 'ugso-test-status'}))
                (hub / 'status-client' / 'mosquitto_sub').write_text('-u user0\n-P dummy-password-0\n')
                (hub / 'status-client' / 'mosquitto_sub').chmod(0o600)
                monitor = BridgeStatusMonitor(hub)
                settings['bind'] = '127.0.0.1'
                inventory = {'available': True, 'invocation': 'a' * 32,
                             'users': {'user0': [{'client_id': 'ugso-test-status'}]}}

                def expect_status(key, status):
                    last = None
                    for _ in range(60):
                        last = monitor.snapshot(settings, inventory, targets, True)
                        if last[key]['connection_status'] == status:
                            return
                        time.sleep(0.1)
                    self.fail(f'Bridge status did not converge: {last}')

                for key in identifiers:
                    expect_status(key, 'connected')
                for key in identifiers:
                    read(0, f'ugso/distributor/bridges/{key}/state', b'1')
                for topic, value in [('ugso-test/device/state', 'state-value'), ('homeassistant/sensor/ugso-test/config', 'discovery-value')]:
                    self.assertEqual(client('mosquitto_pub', 0, topic, '-m', value, '-r', '-q', '1').returncode, 0)
                read(1, 'ugso-test/device/state', b'state-value')
                read(2, 'ugso-test/device/state', b'state-value')
                read(1, 'homeassistant/sensor/ugso-test/config', b'discovery-value')
                denied = client('mosquitto_sub', 2, 'homeassistant/sensor/ugso-test/config', '-C', '1', '-W', '2')
                self.assertNotEqual(denied.returncode, 0)
                self.assertEqual(denied.stdout, b'')
                self.assertEqual(client('mosquitto_pub', 2, 'ugso-test/device/set', '-m', 'test-command', '-r', '-q', '1').returncode, 0)
                read(0, 'ugso-test/device/set', b'test-command')
                read(1, 'ugso-test/device/set', b'test-command')
                self.assertEqual(client('mosquitto_pub', 2, 'homeassistant/sensor/remote-only/config', '-m', 'must-not-return', '-r', '-q', '1').returncode, 0)
                denied = client('mosquitto_sub', 0, 'homeassistant/sensor/remote-only/config', '-C', '1', '-W', '2')
                self.assertNotEqual(denied.returncode, 0)
                self.assertEqual(denied.stdout, b'')
                # Disconnect the second real target broker. Local subscription stays
                # alive, so the zero must come from the bridge's own notification.
                processes[1].terminate()
                processes[1].wait(timeout=8)
                expect_status(identifiers[1], 'disconnected')
            finally:
                if monitor:
                    monitor.close()
                for process in reversed(processes):
                    if process.poll() is None:
                        process.terminate()
                    process.wait(timeout=8)
                for stream in logs:
                    stream.close()

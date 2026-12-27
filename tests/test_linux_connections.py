"""Real Mosquitto log messages and live ss inventory, without installing services."""
import json
import os
import shutil
import socket
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

from distributor.connections import ConnectionMonitor, bounded_command, user_connection
from test_linux_broker import AVAILABLE


@unittest.skipUnless(AVAILABLE and shutil.which('ss'), 'Linux Mosquitto and iproute2 required')
class LiveConnectionTests(unittest.TestCase):
    def test_two_clients_same_user_connect_and_disconnect_without_stale_online_state(self):
        import pwd
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            passwd = root / 'passwords'
            passwd.write_text('inventory:dummy-inventory-pass\n')
            subprocess.run(['mosquitto_passwd', '-U', str(passwd)], capture_output=True, check=True)
            with socket.socket() as probe:
                probe.bind(('127.0.0.1', 0))
                port = probe.getsockname()[1]
            config = root / 'mosquitto.conf'
            config.write_text(f'listener {port} 127.0.0.1\nuser {pwd.getpwuid(os.geteuid()).pw_name}\n'
                              f'allow_anonymous false\npassword_file {passwd}\nconnection_messages true\n')
            subscribers = []
            with open(root / 'broker.log', 'wb') as log:
                process = subprocess.Popen(['mosquitto', '-c', str(config)], stdout=log, stderr=log)
                try:
                    for _ in range(50):
                        if process.poll() is not None:
                            self.fail((root / 'broker.log').read_text())
                        try:
                            with socket.create_connection(('127.0.0.1', port), 0.1):
                                break
                        except OSError:
                            time.sleep(0.1)
                    else:
                        self.fail('Test broker did not start')
                    for index, protocol in enumerate(('mqttv5', 'mqttv311')):
                        subscribers.append(subprocess.Popen(['mosquitto_sub', '-h', '127.0.0.1', '-p', str(port),
                            '-u', 'inventory', '-P', 'dummy-inventory-pass', '-i', f'ugso-inventory-{index}',
                            '-V', protocol, '-t', 'ugso-test/inventory'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))

                    def command(args):
                        if args[0].endswith('systemctl'):
                            return 'a' * 32
                        if args[0].endswith('journalctl'):
                            return '\n'.join(json.dumps({'MESSAGE': line.partition(': ')[2]})
                                             for line in (root / 'broker.log').read_text().splitlines())
                        return bounded_command(args)

                    monitor = ConnectionMonitor(command=command)

                    def expect(count):
                        last = None
                        for _ in range(50):
                            monitor.invalidate()
                            snapshot = monitor.snapshot({'bind': '127.0.0.1', 'mqtt_port': port})
                            last = user_connection('inventory', snapshot)
                            if snapshot['available'] and snapshot['complete'] and last['connection_count'] == count:
                                return last
                            time.sleep(0.1)
                        self.fail(f'Connection inventory did not converge: {last}; {(root / "broker.log").read_text()}')

                    result = expect(2)
                    self.assertEqual(result['connection_status'], 'connected')
                    self.assertEqual({c['client_id'] for c in result['clients']}, {'ugso-inventory-0', 'ugso-inventory-1'})
                    subscribers[1].terminate()
                    subscribers[1].wait(timeout=5)
                    expect(1)
                    subscribers[0].terminate()
                    subscribers[0].wait(timeout=5)
                    self.assertEqual(expect(0)['connection_status'], 'disconnected')
                finally:
                    for sub in subscribers:
                        if sub.poll() is None:
                            sub.terminate()
                        sub.wait(timeout=5)
                    if process.poll() is None:
                        process.terminate()
                    process.wait(timeout=5)

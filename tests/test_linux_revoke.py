"""Root-only targeted socket revocation on a disposable loopback broker."""
import json
import os
import signal
import socket
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

from distributor.connections import ConnectionMonitor, bounded_command
from distributor.controller import Controller
from test_linux_broker import AVAILABLE


@unittest.skipUnless(AVAILABLE and hasattr(os, 'geteuid') and os.geteuid() == 0, 'Root Linux test requires NET_ADMIN')
class RevokeIntegrationTests(unittest.TestCase):
    def test_password_reload_and_targeted_kick_preserve_other_session_and_broker(self):
        import paho.mqtt.client as mqtt
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            passwd = root / 'passwords'

            def passwords(users):
                passwd.write_text(''.join(f'{name}:disposable-password\n' for name in users))
                passwd.chmod(0o600)
                subprocess.run(['mosquitto_passwd', '-U', str(passwd)], capture_output=True, check=True)

            passwords(['test', 'live'])
            with socket.socket() as probe:
                probe.bind(('127.0.0.1', 0))
                port = probe.getsockname()[1]
            config = root / 'mosquitto.conf'
            config.write_text(f'listener {port} 127.0.0.1\nuser root\nallow_anonymous false\n'
                              f'password_file {passwd}\nconnection_messages true\n')
            clients = []
            with open(root / 'broker.log', 'wb') as log:
                broker = subprocess.Popen(['mosquitto', '-c', str(config)], stdout=log, stderr=log)
                try:
                    for _ in range(50):
                        try:
                            with socket.create_connection(('127.0.0.1', port), 0.1):
                                break
                        except OSError:
                            time.sleep(0.1)
                    for name in ('test', 'live'):
                        args = {'client_id': name + '-fixture', 'protocol': mqtt.MQTTv5}
                        if hasattr(mqtt, 'CallbackAPIVersion'):
                            args['callback_api_version'] = mqtt.CallbackAPIVersion.VERSION2
                        client = mqtt.Client(**args)
                        client.username_pw_set(name, 'disposable-password')
                        client.reconnect_delay_set(min_delay=30, max_delay=30)
                        client.connect('127.0.0.1', port, 10)
                        client.loop_start()
                        clients.append(client)

                    def command(args):
                        if args[0].endswith('systemctl'):
                            return 'a' * 32
                        if args[0].endswith('journalctl'):
                            return '\n'.join(json.dumps({'MESSAGE': line}) for line in (root / 'broker.log').read_text().splitlines())
                        return bounded_command(args)

                    monitor = ConnectionMonitor(command=command)
                    settings = {'bind': '127.0.0.1', 'mqtt_port': port}
                    for _ in range(50):
                        monitor.invalidate()
                        inventory = monitor.snapshot(settings)
                        if inventory['complete'] and set(inventory['users']) == {'test', 'live'}:
                            break
                        time.sleep(0.1)
                    else:
                        self.fail('Disposable users did not connect')
                    live_port = inventory['users']['live'][0]['port']
                    manager = Controller(root, root / 'backups')
                    manager.monitor = monitor
                    passwords(['live'])
                    broker.send_signal(signal.SIGHUP)
                    time.sleep(0.3)
                    manager.revoke_users({'test'}, settings)
                    monitor.invalidate()
                    after = monitor.snapshot(settings)
                    self.assertNotIn('test', after['users'])
                    self.assertEqual(after['users']['live'][0]['port'], live_port)
                    self.assertIsNone(broker.poll())
                    result = clients[1].publish('isolated-check', 'still-connected', qos=1)
                    result.wait_for_publish(3)
                    self.assertTrue(result.is_published())
                finally:
                    for client in clients:
                        client.disconnect()
                        client.loop_stop()
                    broker.terminate()
                    broker.wait(timeout=5)


if __name__ == '__main__':
    unittest.main()

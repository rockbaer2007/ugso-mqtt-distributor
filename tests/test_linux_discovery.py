"""Real discovery roundtrip on an isolated loopback Mosquitto, no installed services."""
import json
import os
import shutil
import socket
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

from distributor.discovery import DiscoveryEngine

AVAILABLE = os.name == 'posix' and all(shutil.which(x) for x in ('mosquitto', 'mosquitto_pub', 'mosquitto_sub'))


@unittest.skipUnless(AVAILABLE, 'Linux with Mosquitto tools required')
class LiveDiscoveryTests(unittest.TestCase):
    def test_selective_retained_discovery_cleanup_and_stable_id(self):
        import pwd
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with socket.socket() as probe:
                probe.bind(('127.0.0.1', 0))
                port = probe.getsockname()[1]
            config = root / 'broker.conf'
            config.write_text(f'listener {port} 127.0.0.1\nallow_anonymous true\nuser {pwd.getpwuid(os.geteuid()).pw_name}\n')
            process = subprocess.Popen(['mosquitto', '-c', str(config)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            engine = DiscoveryEngine(root)

            def wait_for(predicate):
                for _ in range(100):
                    if predicate():
                        return
                    time.sleep(0.1)
                self.fail('Timed out waiting for isolated discovery roundtrip')

            def pub(topic, payload):
                subprocess.run(['mosquitto_pub', '-h', '127.0.0.1', '-p', str(port), '-t', topic, '-m', payload, '-r', '-q', '1'],
                               check=True, capture_output=True, timeout=5)

            def retained(topic):
                return subprocess.run(['mosquitto_sub', '-h', '127.0.0.1', '-p', str(port), '-t', topic, '-C', '1', '-W', '2'],
                                      capture_output=True, timeout=5)

            try:
                def ready():
                    try:
                        with socket.create_connection(('127.0.0.1', port), 0.1):
                            return True
                    except OSError:
                        return False
                wait_for(ready)
                pub('ioBroker/selected', '{"val":42.5,"ack":true}')
                pub('ioBroker/excluded', '99')
                pub('testdiscovery/sensor/foreign/config', '{"name":"Leave unchanged"}')
                engine.start({'bind': '127.0.0.1', 'mqtt_port': port},
                             {'test': dict(enabled=True, source_type='iobroker', topic_prefix='ioBroker',
                                           discovery_enabled=True, discovery_prefix='testdiscovery')},
                             {'client_id': 'isolated-discovery', 'username': 'test', 'password': 'disposable'})
                wait_for(lambda: len(engine.snapshot()['values']) == 2)
                entry = next(v for v in engine.doc['values'].values() if v['topic'].endswith('/selected'))
                self.assertEqual(engine.desired(), {})
                engine.save(entry['id'], dict(entry['settings'], enabled=True, unit='W', device_class='power', state_class='measurement'))
                wait_for(lambda: any(v['published'] for v in engine.snapshot()['values']))
                topic, payload = engine.configuration(entry)
                received = retained(topic)
                self.assertEqual(received.returncode, 0)
                self.assertEqual(json.loads(received.stdout), json.loads(payload))
                unique_id = json.loads(payload)['unique_id']
                self.assertEqual(retained('ioBroker/selected').stdout.strip(), b'{"val":42.5,"ack":true}')
                engine.save(entry['id'], dict(entry['settings'], enabled=False))
                wait_for(lambda: topic not in engine.doc['managed_topics'])
                self.assertNotEqual(retained(topic).returncode, 0)
                self.assertEqual(json.loads(retained('testdiscovery/sensor/foreign/config').stdout)['name'], 'Leave unchanged')
                engine.save(entry['id'], dict(entry['settings'], enabled=True))
                wait_for(lambda: any(v['published'] for v in engine.snapshot()['values']))
                self.assertEqual(json.loads(retained(topic).stdout)['unique_id'], unique_id)
            finally:
                engine.close()
                process.terminate()
                process.wait(timeout=5)

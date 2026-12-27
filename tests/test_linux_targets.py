"""Real target workers and three disposable loopback brokers, no devices."""
import json
import os
import queue
import socket
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

from distributor.target import Target
from test_linux_broker import AVAILABLE


@unittest.skipUnless(AVAILABLE, 'Linux with Mosquitto tools required')
class TargetIntegrationTests(unittest.TestCase):
    def test_isolated_workers_block_stale_cache_keep_commands_and_reconnect_independently(self):
        import pwd
        import paho.mqtt.client as mqtt
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            processes, streams, clients, targets = [], [], [], []
            ports = []
            for _ in range(3):
                with socket.socket() as probe:
                    probe.bind(('127.0.0.1', 0))
                    ports.append(probe.getsockname()[1])
            self.assertEqual(len(set(ports)), 3)
            inboxes = [queue.Queue() for _ in ports]
            seen = [[] for _ in ports]

            def wait(predicate, message):
                until = time.monotonic() + 10
                while time.monotonic() < until:
                    for index, inbox in enumerate(inboxes):
                        while not inbox.empty():
                            seen[index].append(inbox.get_nowait())
                    if predicate():
                        return
                    time.sleep(0.05)
                self.fail(message)

            def publish(index, topic, payload, retain=True):
                result = clients[index].publish(topic, payload, qos=1, retain=retain)
                result.wait_for_publish(5)
                self.assertTrue(result.is_published())

            def latest(index, topic):
                return next((v for t, v in reversed(seen[index]) if t == topic), None)

            try:
                for index, port in enumerate(ports):
                    folder = root / str(index)
                    folder.mkdir()
                    password = folder / 'passwords'
                    password.write_text('fixture:disposable-password\n')
                    password.chmod(0o600)
                    subprocess.run(['mosquitto_passwd', '-U', str(password)], check=True, capture_output=True)
                    config = folder / 'mosquitto.conf'
                    config.write_text(f'listener {port} 127.0.0.1\nuser {pwd.getpwuid(os.geteuid()).pw_name}\n'
                                      f'allow_anonymous false\npassword_file {password}\n')
                    stream = open(folder / 'broker.log', 'wb')
                    streams.append(stream)
                    process = subprocess.Popen(['mosquitto', '-c', str(config)], stdout=stream, stderr=stream)
                    processes.append(process)
                    for attempt in range(50):
                        try:
                            with socket.create_connection(('127.0.0.1', port), 0.1):
                                break
                        except OSError:
                            if process.poll() is not None:
                                self.fail((folder / 'broker.log').read_text())
                            time.sleep(0.1)
                    args = {'client_id': f'fixture-{index}', 'protocol': mqtt.MQTTv5}
                    if hasattr(mqtt, 'CallbackAPIVersion'):
                        args['callback_api_version'] = mqtt.CallbackAPIVersion.VERSION2
                    client = mqtt.Client(**args)
                    client.username_pw_set('fixture', 'disposable-password')
                    client.on_connect = lambda c, u, f, r, *extra: c.subscribe('#', qos=1)
                    client.on_message = lambda c, u, msg, i=index: inboxes[i].put((msg.topic, msg.payload))
                    client.connect('127.0.0.1', port, 10)
                    client.loop_start()
                    clients.append(client)
                publish(0, 'zigbee2mqtt/bridge/state', 'online')
                publish(0, 'zigbee2mqtt/Fixture', '{"power":42}')
                publish(0, 'homeassistant/sensor/fixture/config', '{"name":"fixture"}')
                # Reproduce a retained replay faster than a constrained target can ACK.
                for number in range(120):
                    publish(0, f'zigbee2mqtt/bulk/{number}', str(number))
                for index in (1, 2):
                    publish(index, 'zigbee2mqtt/bridge/state', 'offline')
                    publish(index, 'zigbee2mqtt/Fixture/set', 'stale-command')
                    publish(index, 'homeassistant/sensor/foreign/config', 'foreign-config')
                configs = []
                for index in (1, 2):
                    config = {'host': '127.0.0.1', 'port': ports[index], 'username': 'fixture', 'password': 'disposable-password',
                              'protocol': 'mqttv50' if index == 1 else 'mqttv311', 'discovery': index == 1,
                              'discovery_prefix': 'homeassistant', 'topics': ['zigbee2mqtt/#', 'ioBroker/#'], 'zigbee_safe': True,
                              'local_host': '127.0.0.1', 'local_port': ports[0], 'local_user': 'fixture', 'local_password': 'disposable-password'}
                    configs.append(config)
                    target = Target(str(index) * 24, config)
                    target.remote.max_inflight_messages_set(1)
                    target.remote.max_queued_messages_set(2)
                    target.start()
                    targets.append(target)
                wait(lambda: all(t.local_online and t.remote_online for t in targets), 'Workers did not connect')
                wait(lambda: latest(1, 'zigbee2mqtt/Fixture') == b'{"power":42}' and latest(2, 'zigbee2mqtt/Fixture') == b'{"power":42}', 'Retained values missing')
                wait(lambda: latest(1, 'homeassistant/sensor/fixture/config') is not None, 'Discovery missing at HA target')
                self.assertIsNone(latest(2, 'homeassistant/sensor/fixture/config'))
                self.assertEqual(latest(0, 'zigbee2mqtt/bridge/state'), b'online')
                self.assertIsNone(latest(0, 'zigbee2mqtt/Fixture/set'))
                self.assertIsNone(latest(0, 'homeassistant/sensor/foreign/config'))
                wait(lambda: all(all(latest(i, f'zigbee2mqtt/bulk/{n}') == str(n).encode() for n in range(120)) for i in (1, 2)),
                     'Retained burst was lost at a full outgoing queue')
                for index in (1, 2):
                    publish(index, f'zigbee2mqtt/Room/Fixture{index}/set', 'synthetic-only', retain=False)
                wait(lambda: all(latest(0, f'zigbee2mqtt/Room/Fixture{i}/set') == b'synthetic-only' for i in (1, 2)), 'Command return path missing')
                # A hostile old offline status must not overwrite the central source.
                publish(2, 'zigbee2mqtt/bridge/state', 'old-offline')
                publish(2, 'homeassistant/sensor/foreign/config', 'old-discovery')
                publish(0, 'zigbee2mqtt/Fixture', '{"power":43}')
                wait(lambda: latest(2, 'zigbee2mqtt/Fixture') == b'{"power":43}', 'Values stopped updating')
                self.assertEqual(latest(0, 'zigbee2mqtt/bridge/state'), b'online')
                # Restart target 2 only. The hub, target 1 and observer sessions stay up.
                target_one = targets[0].remote
                central_pids = [p.pid for p in processes]
                targets[1].close()
                replacement = Target('2' * 24, configs[1])
                targets[1] = replacement
                replacement.start()
                wait(lambda: replacement.local_online and replacement.remote_online, 'Independent target reconnect failed')
                publish(0, 'zigbee2mqtt/Fixture', '{"power":44}')
                wait(lambda: all(latest(i, 'zigbee2mqtt/Fixture') == b'{"power":44}' for i in (1, 2)), 'Updates failed after target restart')
                self.assertTrue(target_one.is_connected())
                self.assertEqual([p.pid for p in processes], central_pids)
                self.assertTrue(all(c.is_connected() for c in clients))
                self.assertEqual(latest(0, 'zigbee2mqtt/bridge/state'), b'online')
            finally:
                for target in targets:
                    target.close()
                for client in clients:
                    client.disconnect()
                    client.loop_stop()
                for process in processes:
                    process.terminate()
                    process.wait(timeout=8)
                for stream in streams:
                    stream.close()


if __name__ == '__main__':
    unittest.main()

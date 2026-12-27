"""One independently supervised MQTT target; credentials never appear in argv."""
import collections
import hashlib
import json
import re
import signal
import sys
import threading
import time

from .config import BASE


def command_topic(topic, roots):
    """Friendly names may contain slashes. Match commands at any name depth."""
    for root in roots:
        if not topic.startswith(root + '/'):
            continue
        parts = topic[len(root) + 1:].split('/')
        if parts[:2] == ['bridge', 'request'] and len(parts) > 2:
            return True
        if any(part in ('set', 'get') for part in parts[1:]):
            return True
    return False


def zigbee_roots(filters):
    return {f[:-2] for f in filters if f.endswith('/#') and '/' not in f[:-2]
            and f[:-2].lower().startswith(('zigbee', 'z2m'))}


def permits_return(config, topic, retained=False):
    import paho.mqtt.client as mqtt
    prefix = config['discovery_prefix']
    # Discovery always belongs to its producer. Never import another broker's cache.
    if topic == prefix or topic.startswith(prefix + '/'):
        return bool(config['discovery'] and topic == prefix + '/status' and not retained)
    if not any(mqtt.topic_matches_sub(f, topic) for f in config['topics']):
        return False
    roots = zigbee_roots(config['topics'])
    is_command = command_topic(topic, roots)
    if retained and is_command:
        return False
    if config.get('zigbee_safe', True) and any(topic == root or topic.startswith(root + '/') for root in roots):
        return is_command
    return True


class Echoes:
    """Bounded one-use echo tracking for MQTT 3 targets without No Local."""
    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self.items = collections.OrderedDict()
        self.lock = threading.Lock()

    def key(self, topic, payload):
        return topic, hashlib.sha256(payload).digest()

    def mark(self, topic, payload):
        key = self.key(topic, payload)
        with self.lock:
            count, _ = self.items.pop(key, (0, 0))
            self.items[key] = (count + 1, self.clock() + 15)
            while len(self.items) > 2048:
                self.items.popitem(last=False)

    def consume(self, topic, payload):
        key = self.key(topic, payload)
        with self.lock:
            item = self.items.get(key)
            if not item:
                return False
            count, until = item
            if until < self.clock() or count <= 1:
                self.items.pop(key, None)
            else:
                self.items[key] = (count - 1, until)
            return until >= self.clock()


class Outbox:
    """Bounded FIFO; callbacks never wait for the other client's network loop."""
    def __init__(self):
        self.lock = threading.Lock()
        self.items = collections.deque()
        self.size = 0

    def put(self, message):
        packet = (message.topic, bytes(message.payload), min(message.qos, 1), bool(message.retain))
        size = len(packet[0].encode()) + len(packet[1]) + 64
        with self.lock:
            if len(self.items) >= 4096 or self.size + size > 16 * 1024 * 1024:
                return False
            self.items.append((packet, size))
            self.size += size
        return True

    def peek(self):
        with self.lock:
            return self.items[0] if self.items else None

    def sent(self, item):
        with self.lock:
            if self.items and self.items[0] is item:
                self.size -= self.items.popleft()[1]

    def clear(self):
        with self.lock:
            self.items.clear()
            self.size = 0


class Target:
    def __init__(self, ident, config):
        import paho.mqtt.client as mqtt
        self.mqtt = mqtt
        self.ident, self.config = ident, config
        self.lock = threading.RLock()
        self.local_online = self.remote_online = False
        self.remote_echo = Echoes()
        self.to_remote, self.to_local = Outbox(), Outbox()
        self.stopped, self.wake, self.failed = threading.Event(), threading.Event(), threading.Event()
        self.forwarder = None
        self.remote_v5 = config['protocol'] == 'mqttv50'
        self.status_topic = f'ugso/distributor/bridges/{ident}/state'
        self.local = self.client('ugso-local-' + ident, mqtt.MQTTv5)
        self.remote = self.client('ugso-' + ident, mqtt.MQTTv5 if self.remote_v5 else mqtt.MQTTv311)
        self.local.username_pw_set(config['local_user'], config['local_password'])
        self.remote.username_pw_set(config['username'], config['password'])
        self.local.will_set(self.status_topic, '0', qos=1, retain=True)
        self.local.on_connect = self.local_connect
        self.remote.on_connect = self.remote_connect
        self.local.on_message = self.local_message
        self.remote.on_message = self.remote_message
        self.local.on_disconnect = self.local_disconnect
        self.remote.on_disconnect = self.remote_disconnect

    def client(self, name, protocol):
        args = {'client_id': name, 'protocol': protocol}
        if hasattr(self.mqtt, 'CallbackAPIVersion'):
            args['callback_api_version'] = self.mqtt.CallbackAPIVersion.VERSION2
        client = self.mqtt.Client(**args)
        client.reconnect_delay_set(min_delay=1, max_delay=30)
        client.max_queued_messages_set(64)
        client.max_inflight_messages_set(20)
        return client

    def status(self):
        if self.local_online:
            self.local.publish(self.status_topic, '1' if self.remote_online else '0', qos=1, retain=True)

    def local_connect(self, client, userdata, flags, reason, *extra):
        with self.lock:
            self.local_online = getattr(reason, 'value', reason) == 0
            if self.local_online:
                filters = list(self.config['topics'])
                if self.config['discovery']:
                    filters.append(self.config['discovery_prefix'] + '/#')
                for topic in set(filters):
                    client.subscribe(topic, options=self.mqtt.SubscribeOptions(qos=1, noLocal=True, retainAsPublished=True))
                self.status()

    def remote_connect(self, client, userdata, flags, reason, *extra):
        with self.lock:
            self.remote_online = getattr(reason, 'value', reason) == 0
            if self.remote_online:
                filters = list(self.config['topics'])
                if self.config['discovery']:
                    filters.append(self.config['discovery_prefix'] + '/status')
                for topic in set(filters):
                    if self.remote_v5:
                        client.subscribe(topic, options=self.mqtt.SubscribeOptions(qos=1, noLocal=True, retainAsPublished=True))
                    else:
                        client.subscribe(topic, qos=1)
                # Obtain the authoritative retained snapshot again after a target reconnect.
                # The local broker and other targets stay connected.
                if self.local_online:
                    self.local_connect(self.local, None, None, 0)
            self.status()

    def local_disconnect(self, *args):
        with self.lock:
            self.local_online = False
            self.to_local.clear()
            self.to_remote.clear()

    def remote_disconnect(self, *args):
        with self.lock:
            self.remote_online = False
            self.to_remote.clear()
            self.to_local.clear()
            self.status()

    def local_message(self, client, userdata, message):
        if len(message.payload) > 1048576:
            return
        if message.retain and command_topic(message.topic, zigbee_roots(self.config['topics'])):
            return
        with self.lock:
            if not self.remote_online:
                return
            if not self.to_remote.put(message):
                self.failed.set()
            self.wake.set()

    def remote_message(self, client, userdata, message):
        if len(message.payload) > 1048576:
            return
        if not self.remote_v5 and self.remote_echo.consume(message.topic, message.payload):
            return
        if not permits_return(self.config, message.topic, message.retain):
            return
        with self.lock:
            if self.local_online:
                if not self.to_local.put(message):
                    self.failed.set()
                self.wake.set()

    def drain(self, outbox, client, remote):
        for _ in range(32):
            if self.stopped.is_set() or not (self.local_online and self.remote_online):
                return
            item = outbox.peek()
            if item is None:
                return
            (topic, payload, qos, retained), _ = item
            echo = remote and not self.remote_v5
            if echo:
                self.remote_echo.mark(topic, payload)
            result = client.publish(topic, payload, qos=qos, retain=retained)
            if result.rc:
                if echo:
                    self.remote_echo.consume(topic, payload)
                # Keep the head until Paho's in-flight queue has capacity again.
                # Network callbacks remain free to process the required PUBACKs.
                return
            outbox.sent(item)

    def forward(self):
        while not self.stopped.is_set():
            self.wake.clear()
            self.drain(self.to_local, self.local, False)
            self.drain(self.to_remote, self.remote, True)
            self.wake.wait(0.02)

    def start(self):
        self.forwarder = threading.Thread(target=self.forward, name='mqtt-target-forwarder', daemon=True)
        self.forwarder.start()
        self.local.connect_async(self.config['local_host'], self.config['local_port'], keepalive=30)
        self.remote.connect_async(self.config['host'], self.config['port'], keepalive=30)
        self.local.loop_start()
        self.remote.loop_start()

    def close(self):
        self.stopped.set()
        self.wake.set()
        if self.forwarder:
            self.forwarder.join(timeout=5)
        with self.lock:
            self.remote_online = False
            self.status()
        self.remote.disconnect()
        self.remote.loop_stop()
        self.local.disconnect()
        self.local.loop_stop()


def main():
    ident = sys.argv[1] if len(sys.argv) == 2 else ''
    if not re.fullmatch(r'[a-f0-9]{24}', ident):
        raise SystemExit('Ungültige Ziel-ID.')
    config = json.loads((BASE / 'targets' / (ident + '.json')).read_text(encoding='utf-8'))
    stopped = threading.Event()
    signal.signal(signal.SIGTERM, lambda *args: stopped.set())
    signal.signal(signal.SIGINT, lambda *args: stopped.set())
    target = Target(ident, config)
    try:
        target.start()
        while not stopped.wait(0.25):
            if target.failed.is_set():
                raise SystemExit('MQTT-Ziel: Zwischenablage voll; eigener Zieldienst wird neu aufgebaut.')
    finally:
        target.close()


if __name__ == '__main__':
    main()

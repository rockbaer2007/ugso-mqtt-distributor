"""Opt-in per-value Home Assistant discovery for explicitly assigned ioBroker topics."""
import copy
import datetime
import hashlib
import json
import math
import re
import secrets
import threading
import time
from pathlib import Path

from .config import atomic

COMPONENTS = ('sensor', 'binary_sensor', 'switch', 'number')
PREFIX = re.compile(r'[A-Za-z0-9._-]+(?:/[A-Za-z0-9._-]+)*')
SENSOR_UNITS = {'temperature': ('°C', '°F', 'K'), 'power': ('W', 'kW'), 'energy': ('Wh', 'kWh', 'MWh', 'J', 'kJ', 'MJ'),
                'battery': ('%',), 'humidity': ('%',), 'voltage': ('V', 'mV'), 'current': ('A', 'mA'),
                'frequency': ('Hz', 'kHz'), 'illuminance': ('lx',), 'pressure': ('Pa', 'hPa', 'kPa', 'bar', 'mbar'),
                'signal_strength': ('dB', 'dBm'), 'water': ('L', 'm³'), 'volume': ('L', 'm³'), 'duration': ('s', 'min', 'h')}
BINARY_CLASSES = {'', 'battery', 'battery_charging', 'cold', 'connectivity', 'door', 'garage_door', 'gas', 'heat',
                  'light', 'lock', 'moisture', 'motion', 'moving', 'occupancy', 'opening', 'plug', 'power', 'presence',
                  'problem', 'running', 'safety', 'smoke', 'sound', 'tamper', 'update', 'vibration', 'window'}


def source_settings(entry):
    return {key: entry.get(key, default) for key, default in
            [('source_type', 'standard'), ('topic_prefix', ''), ('discovery_enabled', False), ('discovery_prefix', 'homeassistant')]}


def validate_source(value):
    result = source_settings(value)
    if result['source_type'] not in ('standard', 'iobroker') or type(result['discovery_enabled']) is not bool:
        raise ValueError('Quelltyp und Discovery-Auswahl prüfen.')
    for key in ('topic_prefix', 'discovery_prefix'):
        prefix = result[key]
        if not isinstance(prefix, str):
            raise ValueError('Ungültiger Topic-Präfix.')
        if key == 'topic_prefix' and prefix.endswith('/#'):
            prefix = prefix[:-2]
        if (prefix or key == 'discovery_prefix' or result['source_type'] == 'iobroker') and (not PREFIX.fullmatch(prefix) or len(prefix) > 128):
            raise ValueError('Einen konkreten Präfix ohne Platzhalter angeben, z. B. ioBroker.')
        result[key] = prefix
    if result['source_type'] == 'iobroker':
        prefix = result['topic_prefix']
        discovery = result['discovery_prefix']
        if prefix.split('/')[0] in ('homeassistant', 'ugso') or prefix == discovery or prefix.startswith(discovery + '/') or discovery.startswith(prefix + '/'):
            raise ValueError('ioBroker-Quelle darf keinen internen oder Discovery-Bereich umfassen.')
    return result


def check_sources(users):
    assigned = []
    discovery_prefixes = []
    for name, user in users.items():
        source = validate_source(user)
        if source['source_type'] != 'iobroker':
            continue
        prefix = source['topic_prefix']
        if any(prefix == other or prefix.startswith(other + '/') or other.startswith(prefix + '/') for other in assigned):
            raise ValueError('ioBroker-Topicbereiche verschiedener Benutzer dürfen sich nicht überschneiden.')
        assigned.append(prefix)
        discovery_prefixes.append(source['discovery_prefix'])
    if any(data == discovery or data.startswith(discovery + '/') or discovery.startswith(data + '/')
           for data in assigned for discovery in discovery_prefixes):
        raise ValueError('Datenbereiche dürfen sich mit keinem Discovery-Bereich überschneiden.')


def scalar_values(payload):
    text = payload.decode('utf-8', errors='strict')
    try:
        value = json.loads(text, parse_constant=lambda value: (_ for _ in ()).throw(ValueError()))
        encoded = True
    except RecursionError:
        return []
    except ValueError:
        value, encoded = text, False
    start = ()
    if isinstance(value, dict) and 'val' in value and any(key in value for key in ('ack', 'ts', 'lc', 'from')):
        value, start = value['val'], ('val',)
    found = []

    def walk(item, path):
        if len(found) >= 32 or len(path) > 5:
            return
        if isinstance(item, dict):
            for key, child in list(item.items())[:32]:
                if isinstance(key, str) and len(key) <= 128 and not any(ord(c) < 32 for c in key):
                    walk(child, (*path, key))
        elif isinstance(item, (str, int, float, bool)) and (not isinstance(item, float) or math.isfinite(item)):
            found.append((path, item, encoded))
    walk(value, start)
    return found


def default_spec(name, value):
    return {'enabled': False, 'name': name[:80], 'component': 'binary_sensor' if isinstance(value, bool) else 'sensor',
            'unit': '', 'device_class': '', 'state_class': '', 'command_topic': '',
            'payload_on': 'true' if isinstance(value, bool) else 'ON', 'payload_off': 'false' if isinstance(value, bool) else 'OFF',
            'min': 0, 'max': 100, 'step': 1}


def validate_spec(value):
    keys = set(default_spec('value', 0))
    if not isinstance(value, dict) or set(value) != keys:
        raise ValueError('Ungültige Entitätseinstellungen.')
    result = dict(value)
    if type(value['enabled']) is not bool or value['component'] not in COMPONENTS:
        raise ValueError('Entitätstyp und Auswahl prüfen.')
    for key, length in [('name', 80), ('unit', 32), ('device_class', 40), ('command_topic', 256), ('payload_on', 128), ('payload_off', 128)]:
        if not isinstance(value[key], str) or len(value[key]) > length or any(ord(c) < 32 for c in value[key]):
            raise ValueError('Ungültiger Name, Topic oder Payload.')
    if not value['name'].strip():
        raise ValueError('Ein Entitätsname ist erforderlich.')
    if value['state_class'] not in ('', 'measurement', 'total', 'total_increasing'):
        raise ValueError('Ungültige Zustandsklasse.')
    component, device = value['component'], value['device_class']
    if component == 'binary_sensor' and device not in BINARY_CLASSES:
        raise ValueError('Ungültige Binärsensor-Geräteklasse.')
    if component in ('sensor', 'number') and device and device not in SENSOR_UNITS:
        raise ValueError('Diese Geräteklasse wird im Editor noch nicht unterstützt.')
    if device in SENSOR_UNITS and component in ('sensor', 'number') and value['unit'] not in SENSOR_UNITS[device]:
        raise ValueError('Einheit passt nicht zur Geräteklasse.')
    if component != 'sensor' and value['state_class']:
        raise ValueError('Zustandsklasse ist nur für Sensoren verfügbar.')
    if device == 'energy' and value['state_class'] == 'measurement':
        raise ValueError('Energie benötigt total oder total_increasing als Zustandsklasse.')
    if component == 'switch' and device:
        raise ValueError('Für Schalter die Geräteklasse leer lassen.')
    if component in ('binary_sensor', 'switch') and value['unit']:
        raise ValueError('Binärsensor und Schalter benötigen keine Einheit.')
    if component in ('number', 'switch') and value['enabled']:
        topic = value['command_topic']
        if not topic or any(c in topic for c in ('#', '+', '\x00')) or topic.startswith(('homeassistant/', 'ugso/')):
            raise ValueError('Ein konkretes Befehls-Topic ist für steuerbare Entitäten erforderlich.')
    if component in ('binary_sensor', 'switch') and (not value['payload_on'] or not value['payload_off'] or value['payload_on'] == value['payload_off']):
        raise ValueError('Ein- und Aus-Payload müssen verschieden und ausgefüllt sein.')
    for key in ('min', 'max', 'step'):
        if type(value[key]) not in (int, float) or not math.isfinite(value[key]):
            raise ValueError('Endliche Zahlen für Min, Max und Schritt angeben.')
    if value['min'] >= value['max'] or value['step'] <= 0:
        raise ValueError('Min muss kleiner als Max und Schritt positiv sein.')
    return result


class DiscoveryEngine:
    def __init__(self, base):
        self.base = Path(base)
        path = self.base / 'discovery.json'
        self.doc = json.loads(path.read_text(encoding='utf-8')) if path.exists() else {
            'schema': 1, 'installation_id': secrets.token_hex(12), 'values': {}, 'managed_topics': []}
        if self.doc.get('schema') != 1 or not re.fullmatch('[a-f0-9]{24}', self.doc.get('installation_id', '')):
            raise ValueError('Discovery-Datei hat ein unbekanntes Format. Sicherung prüfen.')
        self.lock = threading.RLock()
        self.sources = {}
        self.client = None
        self.connected = False
        self.runtime = False
        self.dirty = not path.exists()
        self.applied = {}
        self.error = ''
        self.stop_event = threading.Event()
        self.wake = threading.Event()
        self.worker = None
        self.subscribed = set()
        self.last_flush = 0

    def flush(self, force=True):
        with self.lock:
            if self.dirty and (force or time.monotonic() - self.last_flush >= 5):
                atomic(self.base / 'discovery.json', json.dumps(self.doc, ensure_ascii=False, indent=2) + '\n')
                self.dirty = False
                self.last_flush = time.monotonic()

    def configure(self, users):
        check_sources(users)
        with self.lock:
            self.sources = {name: {**source_settings(user), 'enabled': user['enabled']} for name, user in users.items()}
        self.wake.set()

    def observe(self, topic, payload):
        if not isinstance(topic, str) or len(topic) > 256 or len(payload) > 65536:
            return
        with self.lock:
            owners = [(name, source) for name, source in self.sources.items() if source['enabled'] and source['source_type'] == 'iobroker'
                      and (topic == source['topic_prefix'] or topic.startswith(source['topic_prefix'] + '/'))]
            if len(owners) != 1:
                return
            name, _ = owners[0]
            try:
                values = scalar_values(payload)
            except UnicodeError:
                return
            for path, value, encoded in values:
                ident = hashlib.sha256((topic + '\0' + json.dumps(path)).encode()).hexdigest()[:20]
                if ident not in self.doc['values']:
                    if len(self.doc['values']) >= 500:
                        self.error = 'Werteliste ist auf 500 Einträge begrenzt.'
                        continue
                    title = topic.split('/')[-1] + ((' · ' + '.'.join(path)) if path and path != ('val',) else '')
                    self.doc['values'][ident] = {'id': ident, 'topic': topic, 'path': list(path), 'settings': default_spec(title, value)}
                entry = self.doc['values'][ident]
                numeric = isinstance(value, (int, float)) and not isinstance(value, bool)
                if isinstance(value, str):
                    try:
                        numeric = bool(value.strip()) and math.isfinite(float(value))
                    except ValueError:
                        pass
                entry.update(source_user=name, json_encoded=encoded, kind='boolean' if isinstance(value, bool) else 'number' if numeric else 'text',
                             last_value=str(value)[:255], value_length=len(str(value)), last_seen=datetime.datetime.now(datetime.timezone.utc).isoformat())
                self.dirty = True
        self.wake.set()

    def save(self, ident, spec):
        spec = validate_spec(spec)
        with self.lock:
            entry = self.doc['values'].get(ident)
            if entry is None:
                raise ValueError('Wert nicht vorhanden. Zuerst eine Nachricht der Quelle empfangen.')
            if spec['enabled'] and spec['component'] in ('switch', 'number'):
                prefix = self.sources.get(entry['source_user'], {}).get('topic_prefix', '')
                if not prefix or not spec['command_topic'].startswith(prefix + '/'):
                    raise ValueError('Befehls-Topic muss im zugeordneten ioBroker-Topicbereich liegen.')
            if spec['enabled'] and (spec['component'] == 'number' or spec['unit'] or spec['state_class']):
                if entry['kind'] != 'number':
                    raise ValueError('Einheit, Zustandsklasse oder Zahleneingabe erfordern einen numerischen Quellwert.')
            if spec['enabled'] and spec['component'] == 'sensor' and entry.get('value_length', 0) > 255:
                raise ValueError('Sensorzustand ist länger als 255 Zeichen. Ein skalares JSON-Feld verwenden.')
            entry['settings'] = spec
            self.dirty = True
            self.flush()
        self.wake.set()

    def configuration(self, entry):
        spec = entry['settings']
        source = self.sources.get(entry['source_user'], {})
        if not (spec['enabled'] and source.get('enabled') and source.get('source_type') == 'iobroker' and source.get('discovery_enabled')):
            return None
        topic = entry['topic']
        if not (topic == source['topic_prefix'] or topic.startswith(source['topic_prefix'] + '/')):
            return None
        ident, install, component = entry['id'], self.doc['installation_id'], spec['component']
        config_topic = f"{source['discovery_prefix']}/{component}/ugso_{install}/{ident}/config"
        unique_id = f'ugso_mqtt_{install}_{ident}'
        user_id = hashlib.sha256(entry['source_user'].encode()).hexdigest()[:12]
        config = {'name': spec['name'], 'unique_id': unique_id, 'state_topic': topic, 'qos': 1,
                  'device': {'identifiers': [f'ugso_mqtt_{install}_{user_id}'], 'name': 'ioBroker ' + entry['source_user'],
                             'manufacturer': 'UGSo', 'model': 'MQTT ioBroker Quelle'}}
        if entry['json_encoded']:
            expression = 'value_json' + ''.join('[' + json.dumps(part) + ']' for part in entry['path'])
            config['value_template'] = '{% set v = ' + expression + ' %}{{ (v | string | lower) if v is boolean else v }}'
        if component in ('sensor', 'number'):
            if spec['unit']:
                config['unit_of_measurement'] = spec['unit']
        if spec['device_class']:
            config['device_class'] = spec['device_class']
        if component == 'sensor' and spec['state_class']:
            config['state_class'] = spec['state_class']
        if component in ('switch', 'number'):
            config.update(command_topic=spec['command_topic'], retain=False)
        if component in ('binary_sensor', 'switch'):
            config.update(payload_on=spec['payload_on'], payload_off=spec['payload_off'])
        if component == 'number':
            config.update(min=spec['min'], max=spec['max'], step=spec['step'], mode='box')
        return config_topic, json.dumps(config, ensure_ascii=False, sort_keys=True)

    def desired(self):
        with self.lock:
            return dict(result for entry in self.doc['values'].values() if (result := self.configuration(entry)))

    def managed(self, topic):
        install = re.escape(self.doc['installation_id'])
        match = re.fullmatch(r'.+/(?:sensor|binary_sensor|number|switch)/ugso_' + install + r'/([a-f0-9]{20})/config', topic)
        return bool(match and match.group(1) in self.doc['values'])

    def reconcile(self):
        if not self.connected or self.client is None:
            return
        desired = self.desired()
        with self.lock:
            known = {topic for topic in self.doc['managed_topics'] if self.managed(topic)}
            work = [(topic, '') for topic in known - desired.keys()]
            work += [(topic, payload) for topic, payload in desired.items() if self.applied.get(topic) != payload]
            if not work:
                return
            self.doc['managed_topics'] = sorted(known | desired.keys())
            self.dirty = True
            self.flush()  # write-ahead ownership ledger: only our own topics can be removed.
        for topic, payload in work[:50]:
            if self.stop_event.is_set():
                return
            try:
                info = self.client.publish(topic, payload, qos=1, retain=True)
                if info.rc != 0:
                    raise RuntimeError()
                info.wait_for_publish(timeout=4)
                if not info.is_published():
                    raise RuntimeError()
                with self.lock:
                    if payload:
                        self.applied[topic] = payload
                    else:
                        self.applied.pop(topic, None)
                        if topic in self.doc['managed_topics']:
                            self.doc['managed_topics'].remove(topic)
                        self.dirty = True
                    self.error = ''
            except (RuntimeError, ValueError):
                self.error = 'Discovery-Veröffentlichung noch nicht bestätigt; wird erneut versucht.'
                return

    def snapshot(self):
        with self.lock:
            entries = copy.deepcopy(list(self.doc['values'].values()))
            for entry in entries:
                desired = self.configuration(entry)
                entry['published'] = bool(desired and self.connected and self.applied.get(desired[0]) == desired[1])
                entry['unique_id'] = f"ugso_mqtt_{self.doc['installation_id']}_{entry['id']}"
            return {'values': sorted(entries, key=lambda value: (value['source_user'], value['topic'], value['path'])),
                    'connected': self.connected, 'error': self.error}

    def start(self, settings, users, identity):
        self.configure(users)
        self.flush()
        self.runtime = True
        if self.client is None:
            import paho.mqtt.client as mqtt
            args = {'client_id': identity['client_id'] + '-discovery', 'protocol': mqtt.MQTTv5}
            if hasattr(mqtt, 'CallbackAPIVersion'):
                args['callback_api_version'] = mqtt.CallbackAPIVersion.VERSION2
            self.client = mqtt.Client(**args)
            self.client.username_pw_set(identity['username'], identity['password'])

            def connected(client, userdata, flags, reason, *extra):
                self.connected = getattr(reason, 'value', reason) == 0
                self.applied = {}
                self.subscribed = set()
                self.wake.set()

            def message(client, userdata, msg):
                if any(msg.topic == source['discovery_prefix'] + '/status' for source in self.sources.values() if source['source_type'] == 'iobroker'):
                    if msg.payload == b'online':
                        self.applied = {}
                        self.wake.set()
                else:
                    self.observe(msg.topic, msg.payload)

            self.client.on_connect = connected
            self.client.on_disconnect = lambda *args: setattr(self, 'connected', False)
            self.client.on_message = message
            self.client.reconnect_delay_set(min_delay=1, max_delay=30)
            self.client.connect_async(settings['bind'], settings['mqtt_port'], keepalive=30)
            self.client.loop_start()
        if self.worker is None:
            self.stop_event.clear()

            def maintenance():
                while not self.stop_event.is_set():
                    self.wake.wait(5)
                    self.wake.clear()
                    if self.stop_event.wait(0.5):
                        break
                    try:
                        if self.connected:
                            with self.lock:
                                topics = {source['topic_prefix'] + '/#' for source in self.sources.values()
                                          if source['enabled'] and source['source_type'] == 'iobroker'}
                                topics |= {source['discovery_prefix'] + '/status' for source in self.sources.values()
                                           if source['enabled'] and source['source_type'] == 'iobroker'}
                            for topic in self.subscribed - topics:
                                self.client.unsubscribe(topic)
                            for topic in topics - self.subscribed:
                                self.client.subscribe(topic, qos=1)
                            self.subscribed = topics
                            self.reconcile()
                        self.flush(force=False)
                    except Exception:
                        self.error = 'Discovery-Dienst wird erneut geprüft. Lokales Protokoll prüfen.'
            self.worker = threading.Thread(target=maintenance, daemon=True)
            self.worker.start()

    def close(self):
        self.stop_event.set()
        self.wake.set()
        if self.client is not None:
            self.connected = False
            self.client.disconnect()
            self.client.loop_stop()
        if self.worker is not None:
            self.worker.join(timeout=6)
        self.client = None
        self.worker = None
        self.flush()

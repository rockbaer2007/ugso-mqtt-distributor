"""Validated, ID-preserving configuration exchange. Never imports system paths."""
import copy
import hashlib
import json
import re

from .config import bridge, username, validate
from .discovery import check_sources, source_settings, validate_source, validate_spec

LIMIT = 2 * 1024 * 1024
FORMAT = 'ugso-mqtt-distributor-settings'


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)


def discovery_config(doc):
    result = copy.deepcopy(doc)
    result.pop('managed_topics', None)
    for entry in result['values'].values():
        for field in ('last_value', 'last_seen'):
            entry.pop(field, None)
    return result


def export_config(settings, users, bridges, discovery):
    return {'format': FORMAT, 'schema': 1, 'settings': copy.deepcopy(settings),
            'users': copy.deepcopy(users), 'bridges': copy.deepcopy(bridges),
            'discovery': discovery_config(discovery)}


def import_config(document, current):
    """Merge exported settings; unmentioned current objects are retained."""
    if not isinstance(document, dict) or set(document) != {'format', 'schema', 'settings', 'users', 'bridges', 'discovery'}:
        raise ValueError('Keine unterstützte Einstellungsdatei.')
    if document['format'] != FORMAT or type(document['schema']) is not int or document['schema'] != 1:
        raise ValueError('Unbekanntes Exportformat oder unbekannte Version.')
    try:
        if len(canonical(document).encode('utf-8')) > LIMIT:
            raise ValueError('Einstellungsdatei ist größer als 2 MiB.')
    except (TypeError, RecursionError, OverflowError) as exc:
        raise ValueError('Ungültige Einstellungsdatei.') from exc
    result = copy.deepcopy(current)
    imported = validate(document['settings'])
    # A portable export never changes the installation's LAN access boundary.
    for field in ('bind', 'network'):
        imported[field] = current['settings'][field]
    result['settings'] = validate(imported)
    if not isinstance(document['users'], dict) or not isinstance(document['bridges'], dict):
        raise ValueError('Benutzer- und Ziellisten müssen Objekte sein.')
    for name, entry in document['users'].items():
        username(name)
        allowed = {'hash', 'enabled', *source_settings({})}
        if not isinstance(entry, dict) or set(entry) - allowed or not {'hash', 'enabled'} <= set(entry):
            raise ValueError('Ungültiger Benutzer im Import.')
        hashed = entry['hash']
        if not isinstance(hashed, str) or not re.fullmatch(r'\$(?:6|7)\$[A-Za-z0-9+/=$.]{8,500}', hashed):
            raise ValueError('Ungültiger Mosquitto-Passworthash.')
        if type(entry['enabled']) is not bool:
            raise ValueError('Ungültiger Benutzerstatus.')
        validate_source(entry)
        result['users'][name] = copy.deepcopy(entry)
    if len(result['users']) > 100:
        raise ValueError('Höchstens 100 MQTT-Zugänge werden unterstützt.')
    check_sources(result['users'])
    for ident, entry in document['bridges'].items():
        if not re.fullmatch(r'[a-f0-9]{24}', ident) or not isinstance(entry, dict):
            raise ValueError('Ungültige Ziel-ID.')
        target = bridge({k: v for k, v in entry.items() if k != 'password'})
        secret = entry.get('password')
        if not isinstance(secret, str) or not 1 <= len(secret) <= 256 or secret != secret.strip() or any(ord(c) < 32 for c in secret):
            raise ValueError('Ungültiges Zielpasswort.')
        result['bridges'][ident] = {**target, 'password': secret}
    if len(result['bridges']) > 20:
        raise ValueError('Höchstens 20 MQTT-Ziele werden unterstützt.')
    endpoints = [(b['host'], b['port']) for b in result['bridges'].values()]
    if (result['settings']['bind'], result['settings']['mqtt_port']) in endpoints:
        raise ValueError('Der Verteiler darf nicht mit sich selbst verbunden werden.')
    if len(set(endpoints)) != len(endpoints):
        raise ValueError('Ein Zielbroker ist mehrfach eingetragen; bestehende Ziel-ID verwenden.')
    doc = document['discovery']
    if not isinstance(doc, dict) or set(doc) != {'schema', 'installation_id', 'values'} or type(doc['schema']) is not int or doc['schema'] != 1:
        raise ValueError('Ungültiger Discovery-Export.')
    if not isinstance(doc['installation_id'], str) or not re.fullmatch(r'[a-f0-9]{24}', doc['installation_id']) or not isinstance(doc['values'], dict):
        raise ValueError('Ungültige Discovery-ID oder Werteliste.')
    old = current['discovery']
    if doc['installation_id'] != old['installation_id'] and old['values']:
        raise ValueError('Discovery-Installations-ID weicht ab. Vorhandene Entitäts-IDs werden nicht ersetzt.')
    result['discovery']['installation_id'] = doc['installation_id']
    for ident, entry in doc['values'].items():
        fields = {'id', 'topic', 'path', 'settings', 'source_user', 'json_encoded', 'kind', 'value_length'}
        if not isinstance(entry, dict) or set(entry) != fields or entry['id'] != ident:
            raise ValueError('Ungültiger Discovery-Wert.')
        topic, path = entry['topic'], entry['path']
        if not isinstance(topic, str) or not topic or len(topic) > 256 or any(c in topic for c in ('\x00', '#', '+')):
            raise ValueError('Ungültiges Daten-Topic.')
        if not isinstance(path, list) or len(path) > 5 or any(not isinstance(p, str) or len(p) > 128 or any(ord(c) < 32 for c in p) for p in path):
            raise ValueError('Ungültiger JSON-Pfad.')
        expected = hashlib.sha256((topic + '\0' + json.dumps(tuple(path))).encode()).hexdigest()[:20]
        if ident != expected:
            raise ValueError('Discovery-ID passt nicht zum Daten-Topic und JSON-Pfad.')
        username(entry['source_user'])
        spec = validate_spec(entry['settings'])
        if type(entry['json_encoded']) is not bool or entry['kind'] not in ('boolean', 'number', 'text') or type(entry['value_length']) is not int or not 0 <= entry['value_length'] <= 65536:
            raise ValueError('Ungültige Wertemetadaten.')
        if spec['enabled']:
            source = result['users'].get(entry['source_user'], {})
            prefix = source.get('topic_prefix', '')
            if spec['component'] in ('switch', 'number') and (not prefix or not spec['command_topic'].startswith(prefix + '/')):
                raise ValueError('Befehls-Topic liegt außerhalb der ioBroker-Quelle.')
            if (spec['component'] == 'number' or spec['unit'] or spec['state_class']) and entry['kind'] != 'number':
                raise ValueError('Numerische Discovery-Einstellungen benötigen einen Zahlenwert.')
            if spec['component'] == 'sensor' and entry['value_length'] > 255:
                raise ValueError('Sensorzustand ist länger als 255 Zeichen.')
        merged = {**entry, 'last_value': '', 'last_seen': ''}
        for key in ('last_value', 'last_seen'):
            merged[key] = old['values'].get(ident, {}).get(key, '')
        result['discovery']['values'][ident] = copy.deepcopy(merged)
    if len(result['discovery']['values']) > 500:
        raise ValueError('Höchstens 500 Discovery-Werte werden unterstützt.')
    return result


def changes(current, candidate):
    result = {}
    for field in ('users', 'bridges'):
        before, after = current[field], candidate[field]
        result[field] = {'added': sorted(set(after) - set(before)),
                         'changed': sorted(k for k in before if canonical(before[k]) != canonical(after[k]))}
    before, after = discovery_config(current['discovery']), discovery_config(candidate['discovery'])
    result['discovery'] = {'added': len(set(after['values']) - set(before['values'])),
                           'changed': sum(before['values'][k] != after['values'][k] for k in before['values'])}
    result['settings'] = [k for k in current['settings'] if current['settings'][k] != candidate['settings'][k]]
    result['broker_restart'] = 'mqtt_port' in result['settings']
    result['web_restart'] = 'web_port' in result['settings']
    return result

const test = require('node:test');
const assert = require('node:assert/strict');
const bridge = require('./zigbee2mqtt-keller-json.js');

function fixture() {
    const objects = new Map(), states = new Map(), subscriptions = [], sent = [], logs = [];
    const name = 'Lampe.Keller';
    const topic = 'zigbee2mqtt-keller/' + name;
    const source = 'mqtt.0.zigbee2mqtt-keller.Lampe_Keller';
    const metadataId = 'mqtt.0.zigbee2mqtt-keller.bridge.devices';
    const exposes = [{ type: 'light', features: [
        { type: 'binary', property: 'state', access: 7, value_on: 'ON', value_off: 'OFF' },
        { type: 'numeric', property: 'brightness', access: 7, value_min: 0, value_max: 254 },
        { type: 'numeric', property: 'battery', access: 1 },
        { type: 'composite', property: 'color', access: 2, features: [
            { type: 'numeric', property: 'x', access: 7, value_min: 0, value_max: 1 },
        ] },
    ] }];
    objects.set(source, { type: 'state', native: { topic } });
    objects.set(metadataId, { type: 'state', native: { topic: 'zigbee2mqtt-keller/bridge/devices' } });
    states.set(source, { val: JSON.stringify({ state: 'ON', brightness: 30, battery: 88, color: { x: 0.3 }, list: [1, 2] }), ack: true, ts: Date.now() });
    states.set(metadataId, { val: JSON.stringify([{ friendly_name: name, definition: { exposes } }]), ack: true, ts: Date.now() });
    states.set('system.adapter.mqtt.0.alive', { val: true, ack: true });
    const root = bridge.CONFIG.ROOT + '.devices.' + bridge.segment(name);
    const api = {
        getObjectAsync: async id => objects.get(id),
        setObjectAsync: async (id, object) => objects.set(id, object),
        createStateAsync: async (id, initial, force, common, native) => {
            // Echter ioBroker-Overload: Objekt im zweiten Argument wäre common statt Anfangswert.
            assert.ok(initial === null || typeof initial !== 'object', 'createStateAsync benötigt hier einen skalaren Anfangswert');
            assert.equal(force, false);
            assert.equal(objects.has(id), false);
            objects.set(id, { _id: id, type: 'state', common, native });
            states.set(id, { val: initial, ack: true, ts: Date.now() });
        },
        setStateChangedAsync: async (id, state) => states.set(id, { ...state, ts: Date.now() }),
        setStateAsync: async (id, state) => states.set(id, { ...state, ts: Date.now() }),
        getStateAsync: async id => states.get(id),
        on: (pattern, callback) => { const subscription = { pattern, callback }; subscriptions.push(subscription); return subscription; },
        onStop: () => {},
        unsubscribe: () => {},
        $: pattern => ({ each: callback => [...states.keys()].filter(id => id.startsWith(pattern.slice(0, -1))).forEach(callback) }),
        sendTo: (instance, action, message, callback) => { sent.push({ instance, action, ...message }); callback({ result: true }); },
        log: (message, level) => logs.push({ message, level }),
    };
    async function emit(id, val, ack, ts = Date.now() + 1) {
        const state = { val, ack, ts };
        states.set(id, state);
        for (const { pattern, callback } of subscriptions) {
            if (pattern.id.test(id) && ack === pattern.ack) callback({ id, state });
        }
    }
    return { api, objects, states, subscriptions, sent, logs, root, source, topic, metadataId, emit };
}

test('Messwertrollen und Einheiten werden nur aus passenden numerischen Exposes übernommen', () => {
    for (const [property, unit, role] of [
        ['power', 'W', 'value.power'], ['energy', 'kWh', 'value.energy'],
        ['voltage', 'V', 'value.voltage'], ['current', 'A', 'value.current'],
        ['temperature', '°C', 'value.temperature'], ['humidity', '%', 'value.humidity'],
        ['battery', '%', 'value.battery'], ['frequency', 'Hz', 'value.frequency'],
        ['pressure', 'hPa', 'value.pressure'], ['illuminance', 'lx', 'value.brightness'],
        ['linkquality', 'lqi', 'value'], ['output_energy_today', 'kWh', 'value.energy'],
    ]) {
        const feature = { type: 'numeric', property, access: 1, unit };
        assert.deepEqual(bridge.measurementMetadata([property], feature, 'number', false), { role, unit });
        assert.equal(bridge.measurementMetadata([property], feature, 'number', true), null);
        assert.equal(bridge.measurementMetadata([property], feature, 'string', false), null);
    }
    assert.equal(bridge.measurementMetadata(['power'], { type: 'numeric', unit: 'V' }, 'number', false), null);
    assert.equal(bridge.measurementMetadata(['power'], undefined, 'number', false), null);
    assert.equal(bridge.measurementMetadata(['version'], { type: 'numeric' }, 'number', false), null);
});

test('Neue Messpunkte erhalten Rollen/Einheiten; Grenzwerte bleiben Stellwerte, keine Befehle beim Start', async () => {
    const f = fixture();
    const features = [
        { type: 'numeric', property: 'power', access: 1, unit: 'W' },
        { type: 'numeric', property: 'energy', access: 1, unit: 'kWh' },
        { type: 'numeric', property: 'temperature', access: 1, unit: '°C' },
        { type: 'numeric', property: 'over_voltage', access: 7, unit: 'V' },
    ];
    f.states.get(f.metadataId).val = JSON.stringify([{ friendly_name: 'Lampe.Keller', definition: { exposes: features } }]);
    f.states.get(f.source).val = JSON.stringify({ power: 12.3, energy: 94.99, temperature: 21.7, over_voltage: 250 });
    const runtime = await bridge.start(f.api);
    for (const [property, role, unit, value] of [
        ['power', 'value.power', 'W', 12.3], ['energy', 'value.energy', 'kWh', 94.99],
        ['temperature', 'value.temperature', '°C', 21.7], ['over_voltage', 'level', 'V', 250],
    ]) {
        const id = f.root + '.values.' + bridge.segment(property);
        assert.equal(f.objects.get(id).common.role, role);
        assert.equal(f.objects.get(id).common.unit, unit);
        assert.equal(f.objects.get(id).common.write, property === 'over_voltage');
        assert.equal(f.states.get(id).val, value);
    }
    assert.equal(f.sent.length, 0);
    runtime.stop();
});

test('Späte Geräteinformationen ergänzen vorhandene generische Messpunkte mit Sicherung', async () => {
    const f = fixture();
    f.states.delete(f.metadataId);
    f.states.get(f.source).val = '{"power":42.5}';
    const runtime = await bridge.start(f.api);
    const id = f.root + '.values.power';
    const before = structuredClone(f.objects.get(id));
    assert.equal(before.common.role, 'value');
    await f.emit(f.metadataId, JSON.stringify([{ friendly_name: 'Lampe.Keller', definition: { exposes: [
        { type: 'numeric', property: 'power', access: 1, unit: 'W' },
    ] } }]), true);
    await runtime.idle();
    assert.equal(f.objects.get(id).common.role, 'value.power');
    assert.equal(f.objects.get(id).common.unit, 'W');
    assert.equal(f.states.get(id).val, 42.5);
    const backup = JSON.parse(f.states.get(bridge.CONFIG.ROOT + '_helper.backup').val);
    assert.deepEqual(backup.entries[id].object, before);
    const after = structuredClone(f.objects.get(id));
    await f.emit(f.source, '{"power":43}', true);
    await runtime.idle();
    assert.deepEqual(f.objects.get(id), after);
    assert.equal(f.sent.length, 0);
    runtime.stop();
});

test('Eigene Namen, Rollen, Einheiten, ACL und Zusatzkonfiguration bleiben erhalten', async () => {
    const f = fixture();
    f.states.get(f.metadataId).val = JSON.stringify([{ friendly_name: 'Lampe.Keller', definition: { exposes: [
        { type: 'numeric', property: 'power', access: 1, unit: 'W' },
    ] } }]);
    f.states.get(f.source).val = '{"power":42.5}';
    const id = f.root + '.values.power';
    const before = { _id: id, type: 'state', common: { name: 'Eigene Leistung', type: 'number', read: true,
        write: false, role: 'value.custom', unit: 'Eigene Einheit', custom: { history: true } },
        acl: { owner: 'system.user.admin', state: 1636 },
        native: { jsonBridge: 'ugso-z2m-json-v1', topic: f.topic, path: ['power'] } };
    f.objects.set(id, structuredClone(before));
    const runtime = await bridge.start(f.api);
    assert.deepEqual(f.objects.get(id), before);
    assert.equal(f.sent.length, 0);
    runtime.stop();
});

test('Start zerlegt JSON, respektiert Metadaten und sendet nichts', async () => {
    const f = fixture();
    const runtime = await bridge.start(f.api);
    assert.equal(f.states.get(f.root + '.values.battery').val, 88);
    assert.equal(f.states.get(f.root + '.values.color.x').val, 0.3);
    assert.equal(f.states.get(f.root + '.values.list').val, '[1,2]');
    assert.equal(f.states.get(f.root + '.values.state').ack, true);
    assert.equal(f.objects.get(f.root + '.values.state').common.write, true);
    assert.equal(f.objects.get(f.root + '.values.state').common.type, 'boolean');
    assert.equal(f.objects.get(f.root + '.values.state').common.role, 'switch');
    assert.equal(f.states.get(f.root + '.values.state').val, true);
    assert.equal([...f.objects.keys()].some(id => id.includes('.set.')), false);
    assert.equal(f.objects.has(f.root + '.set.battery'), false);
    assert.equal(f.sent.length, 0);
    runtime.stop();
});

test('Neuer gezielter Befehl nutzt unverändertes Topic und kein Retain; Empfang erzeugt kein Echo', async () => {
    const f = fixture();
    const runtime = await bridge.start(f.api);
    await f.emit(f.root + '.values.state', false, false);
    await runtime.idle();
    assert.deepEqual(f.sent, [{ instance: 'mqtt.0', action: 'sendMessage2Client', topic: f.topic + '/set', message: '{"state":"OFF"}', retain: false }]);
    assert.equal(f.states.get(f.root + '.values.state').val, false);
    assert.equal(f.states.get(f.root + '.values.state').ack, false);
    await f.emit(f.source, '{"state":"ON"}', true, 1);
    await runtime.idle();
    assert.equal(f.states.get(f.root + '.values.state').ack, false);
    await f.emit(f.source, '{"state":"OFF","battery":87}', true);
    await runtime.idle();
    assert.equal(f.states.get(f.root + '.values.state').val, false);
    assert.equal(f.states.get(f.root + '.values.state').ack, true);
    assert.equal(f.sent.length, 1);
    await f.emit(f.root + '.values.color.x', 0.5, false);
    await runtime.idle();
    assert.equal(f.sent[1].message, '{"color":{"x":0.5}}');
    runtime.stop();
});

test('Alte Befehle, ungültige Werte, Offline und abgeschaltete Steuerung senden nichts', async () => {
    const f = fixture();
    const runtime = await bridge.start(f.api);
    await f.emit(f.root + '.values.state', false, false, 1);
    await f.emit(f.root + '.values.state', 'OFF', false);
    await f.emit(f.root + '.values.brightness', 255, false);
    await f.emit(f.root + '.values.brightness', '42', false);
    await runtime.idle();
    assert.equal(f.sent.length, 0);
    f.states.set('system.adapter.mqtt.0.alive', { val: false });
    await f.emit(f.root + '.values.state', false, false);
    await runtime.idle();
    assert.equal(f.sent.length, 0);
    runtime.stop();
    const disabled = fixture();
    await bridge.start(disabled.api, { ...bridge.CONFIG, ENABLE_COMMANDS: false });
    assert.equal(disabled.objects.get(disabled.root + '.values.state').common.write, false);
    assert.equal(disabled.sent.length, 0);
});

test('Bestehende Einstellungen bleiben erhalten; fremde Zielobjekte werden nicht überschrieben', async () => {
    const f = fixture();
    const id = f.root + '.values.state';
    const object = { type: 'state', acl: { owner: 'system.user.admin', state: 1636 }, common: { type: 'string', write: false, name: 'Eigener Name', custom: { recorder: true } }, native: { jsonBridge: 'ugso-z2m-json-v1', topic: f.topic, path: ['state'] } };
    f.objects.set(id, object);
    f.states.set(id, { val: 'ON', ack: true, ts: 1 });
    await bridge.start(f.api);
    assert.equal(f.objects.get(id).common.name, 'Eigener Name');
    assert.deepEqual(f.objects.get(id).acl, object.acl);
    assert.deepEqual(f.objects.get(id).common.custom, object.common.custom);
    assert.equal(f.objects.get(id).common.type, 'boolean');
    assert.equal(f.objects.get(id).common.write, true);
    assert.equal(f.states.get(id).val, true);
    const journal = JSON.parse(f.states.get(bridge.CONFIG.ROOT + '_helper.backup').val);
    assert.equal(journal.entries[id].object.common.type, 'string');
    assert.equal(journal.entries[id].state.val, 'ON');
    assert.equal(f.sent.length, 0);
    const foreign = fixture();
    const old = { type: 'state', common: { name: 'Fremder Datenpunkt' }, native: {} };
    foreign.objects.set(foreign.root + '.values.state', old);
    foreign.states.set(foreign.root + '.values.state', { val: 'Erhalten', ack: true });
    await bridge.start(foreign.api);
    assert.equal(foreign.objects.get(foreign.root + '.values.state'), old);
    assert.equal(foreign.states.get(foreign.root + '.values.state').val, 'Erhalten');
    assert.ok(foreign.logs.some(entry => entry.message.includes('bleibt unverändert')));
});

test('Namen kollidieren nicht; reservierte Felder und reine Lesefunktionen sind keine Befehle', () => {
    assert.notEqual(bridge.segment('a.b'), bridge.segment('a_2E_b'));
    assert.notEqual(bridge.segment('a/b'), bridge.segment('a.b'));
    assert.deepEqual(bridge.leaves(JSON.parse('{"__proto__":{"polluted":true},"temperature":20}')), [{ path: ['temperature'], value: 20 }]);
    assert.deepEqual(bridge.exposedControls([{ type: 'numeric', property: 'temperature', access: 1 }]), []);
});

test('Preview ist schreibfrei und alte set-Datenpunkte werden nicht mehr verwendet', async () => {
    const f = fixture();
    const originalObjects = JSON.stringify([...f.objects]);
    const originalStates = JSON.stringify([...f.states]);
    const runtime = await bridge.start(f.api, { ...bridge.CONFIG, MODE: 'preview' });
    assert.equal(JSON.stringify([...f.objects]), originalObjects);
    assert.equal(JSON.stringify([...f.states]), originalStates);
    assert.equal(f.sent.length, 0);
    runtime.stop();
    const legacy = fixture();
    const oldId = legacy.root + '.set.state';
    const oldObject = { type: 'state', common: { type: 'string', write: true }, native: { legacy: true } };
    legacy.objects.set(oldId, oldObject);
    const active = await bridge.start(legacy.api);
    await legacy.emit(oldId, 'OFF', false);
    await active.idle();
    assert.equal(legacy.sent.length, 0);
    assert.equal(legacy.objects.get(oldId), oldObject);
    active.stop();
});

test('Fehlende Objektfreigabe verändert keine bestehende Objektdefinition und sendet nichts', async () => {
    const f = fixture();
    const id = f.root + '.values.state';
    const old = { type: 'state', common: { type: 'string', write: false }, native: { jsonBridge: 'ugso-z2m-json-v1', topic: f.topic, path: ['state'] } };
    f.objects.set(id, old);
    f.states.set(id, { val: 'OFF', ack: true });
    f.api.setObjectAsync = async () => { throw new Error('not allowed'); };
    const runtime = await bridge.start(f.api);
    assert.equal(f.objects.get(id), old);
    assert.equal(f.states.get(id).val, 'OFF');
    assert.equal(f.sent.length, 0);
    assert.ok(f.logs.some(entry => entry.message.includes('Objektänderung')));
    runtime.stop();
});

test('Ohne neue Rückmeldung bleibt derselbe Punkt unbestätigt; Timeout wiederholt keinen Befehl', async t => {
    t.mock.timers.enable({ apis: ['setTimeout'] });
    const f = fixture();
    const runtime = await bridge.start(f.api);
    await f.emit(f.root + '.values.state', false, false);
    await runtime.idle();
    assert.equal(f.states.get(f.root + '.values.state').ack, false);
    t.mock.timers.tick(30001);
    await runtime.idle();
    assert.equal(f.states.get(f.root + '.values.state').ack, false);
    assert.equal(f.states.get(f.root + '.values.state').q, 0x80);
    assert.equal(f.sent.length, 1);
    runtime.stop();
});

test('Exaktes reales mixed-Fehlformat wird vor Reparatur gesichert; ID, ACL und Werte bleiben erhalten', async () => {
    const f = fixture();
    const id = f.root + '.values.state';
    const broken = { _id: id, type: 'state',
        common: { val: null, ack: true, name: id, role: 'state', type: 'mixed' }, native: {},
        from: 'system.adapter.javascript.0', user: 'system.user.admin',
        acl: { object: 1636, state: 1636, owner: 'system.user.admin', ownerGroup: 'system.group.administrator' } };
    f.objects.set(id, broken);
    f.states.set(id, { val: false, ack: true, ts: 1 });
    const runtime = await bridge.start(f.api);
    const repaired = f.objects.get(id);
    assert.equal(repaired._id, id);
    assert.equal(repaired.common.type, 'boolean');
    assert.equal(repaired.common.role, 'switch');
    assert.equal(repaired.common.read, true);
    assert.equal(repaired.common.write, true);
    assert.deepEqual(repaired.acl, broken.acl);
    assert.equal(repaired.native.jsonBridge, 'ugso-z2m-json-v1');
    assert.equal(Object.hasOwn(repaired.common, 'val'), false);
    assert.equal(Object.hasOwn(repaired.common, 'ack'), false);
    const journal = JSON.parse(f.states.get(bridge.CONFIG.ROOT + '_helper.backup').val);
    assert.deepEqual(journal.entries[id].object, broken);
    assert.equal(f.states.get(id).val, true); // Tatsächlicher MQTT-Snapshot ON.
    assert.equal(f.sent.length, 0);
    runtime.stop();
});

test('Ähnliches fremdes mixed-Objekt wird nicht übernommen; eigener Bool-Punkt bekommt Rolle switch', async () => {
    const f = fixture();
    const id = f.root + '.values.state';
    const foreign = { _id: id, type: 'state', common: { name: id, type: 'mixed', role: 'state' }, native: {}, from: 'system.adapter.javascript.0' };
    f.objects.set(id, foreign);
    const runtime = await bridge.start(f.api);
    assert.equal(f.objects.get(id), foreign);
    runtime.stop();
    const own = fixture();
    const ownId = own.root + '.values.state';
    own.objects.set(ownId, { _id: ownId, type: 'state', common: { name: 'Schalter', type: 'boolean', write: true, role: 'state' },
        native: { jsonBridge: 'ugso-z2m-json-v1', topic: own.topic, path: ['state'] } });
    own.states.set(ownId, { val: false, ack: true });
    const active = await bridge.start(own.api);
    assert.equal(own.objects.get(ownId).common.role, 'switch');
    assert.equal(own.objects.get(ownId).common.name, 'Schalter');
    assert.equal(own.sent.length, 0);
    active.stop();
});

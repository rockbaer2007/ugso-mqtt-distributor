const test = require('node:test');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');
const path = require('node:path');

function harness(preferences = {}, inputTopics) {
  class DataSet {
    constructor() { this.items = new Map(); }
    get length() { return this.items.size; }
    clear() { this.items.clear(); }
    add(items) { for (const item of items) this.items.set(item.id, {...item}); }
    get(id) { return this.items.get(id); }
    update(item) { this.items.set(item.id, {...this.get(item.id), ...item}); }
  }
  const timers = new Map();
  let next = 0;
  let initializations = 0;
  const context = {
    nodes: undefined, edges: undefined, network: undefined, pinnedNodes: new Set(),
    document: {hidden: false, createElement: () => ({}), getElementById: () => null},
    localStorage: {getItem: () => JSON.stringify({view: 'topics', ...preferences})},
    vis: {DataSet, Network: class {setOptions() {} fit() {} on() {}}},
    setTimeout: fn => { timers.set(++next, fn); return next; },
    clearTimeout: id => timers.delete(id),
    fetch: async () => ({json: async () => ({data: {topics: (inputTopics || Array.from({length: 3000}, (_, i) => 'test/device' + i + '/state')).map(topic => ({topic}))}})}),
  };
  context.window = context;
  context.mqttuiApp = () => ({init() { initializations++; context.initNetwork(); }});
  vm.createContext(context);
  vm.runInContext(fs.readFileSync(path.join(__dirname, '../distributor/static/mqttui-graph.js'), 'utf8'), context);
  const app = context.mqttuiApp(); app.init(); app.init();
  return {context, timers, count: () => initializations,
    flush() { for (const [id, fn] of [...timers]) { timers.delete(id); fn(); } }};
}

test('3000 topics stay bounded and initialization runs once', async () => {
  const h = harness();
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(h.count(), 1);
  assert.equal(h.context.nodes.length, 400);
  assert.ok([...h.context.nodes.items.values()].every(node => node.size <= 18));
  for (let i = 0; i < 10000; i++) h.context.updateNetwork({topic: 'test/device0/state'});
  assert.equal(h.timers.size, 0, 'disabled animation creates no timers');
});

test('overlapping pulses never inflate nodes or create unbounded timers', async () => {
  const h = harness({animation: true, nodeSize: 11, brokerSize: 18});
  await new Promise(resolve => setImmediate(resolve));
  for (let i = 0; i < 10000; i++) h.context.updateNetwork({topic: 'test/device0/state'});
  assert.equal(h.timers.size, 1);
  assert.equal(h.context.nodes.get('topic:test/device0/state').size, 11);
  h.flush();
  assert.equal(h.timers.size, 0);
  assert.equal(h.context.nodes.get('topic:test/device0/state').borderWidth, 1);
  assert.equal(h.context.nodes.get('topic:test/device0/state').size, 11);
});

test('invalid saved sizes are clamped and prefix filters only graph topics', async () => {
  const h = harness({nodeSize: 99999, maxNodes: 1, prefix: 'other/#'});
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(h.context.nodes.length, 1);
  h.context.updateNetwork({topic: 'other/sensor'}); h.flush();
  assert.equal(h.context.nodes.length, 3);
  assert.equal(h.context.nodes.get('topic:other/sensor').size, 30);
});

test('free layout has finite positions spread across both axes without physics', async () => {
  const h = harness({layout: 'free', physics: false});
  await new Promise(resolve => setImmediate(resolve));
  const positions = [...h.context.nodes.items.values()];
  assert.ok(positions.every(node => Number.isFinite(node.x) && Number.isFinite(node.y)));
  assert.ok(new Set(positions.map(node => Math.round(node.x))).size > 100);
  assert.ok(new Set(positions.map(node => Math.round(node.y))).size > 100);
});

const filteredTopics = ['$SYS/broker/messages/stored', 'homeassistant/sensor/device/config',
  'tasmota/discovery/abcdef/config', 'stat/plug/STATUS', 'tele/plug/SENSOR', 'cmnd/plug/POWER',
  'zigbee2mqtt2/PC/TV Wohnzimmer', 'zigbee2mqtt2/PC/TV Wohnzimmer/state',
  'zigbee2mqtt2/bridge/state', 'zigbee2mqtt2/Window', 'zigbee2mqtt2/Window/contact',
  'device/config', '$SYSother/state', 'homeassistant-other/value'];

test('system and discovery topics default hidden before node limit; normal config/status remain', async () => {
  const h = harness({}, filteredTopics);
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(h.context.nodes.get('topic:$SYS'), undefined);
  assert.equal(h.context.nodes.get('topic:homeassistant'), undefined);
  assert.equal(h.context.nodes.get('topic:tasmota'), undefined);
  for (const topic of ['stat/plug/STATUS', 'device/config', '$SYSother/state', 'homeassistant-other/value']) {
    assert.ok(h.context.nodes.get('topic:' + topic));
  }
  h.context.updateNetwork({topic: '$SYS/broker/new'}); h.flush();
  assert.equal(h.context.nodes.get('topic:$SYS'), undefined);
});

test('both display toggles are independent and restore stored topics without new messages', async () => {
  for (const [showSys, showDiscovery] of [[false, false], [true, false], [false, true], [true, true]]) {
    const h = harness({showSys, showDiscovery}, filteredTopics);
    await new Promise(resolve => setImmediate(resolve));
    assert.equal(Boolean(h.context.nodes.get('topic:$SYS')), showSys);
    assert.equal(Boolean(h.context.nodes.get('topic:homeassistant')), showDiscovery);
    assert.equal(Boolean(h.context.nodes.get('topic:tasmota/discovery')), showDiscovery);
  }
});

test('device view merges Tasmota state/commands and preserves slash-containing Zigbee names', async () => {
  const h = harness({view: undefined}, filteredTopics);
  await new Promise(resolve => setImmediate(resolve));
  for (const ident of ['device:tasmota/plug', 'instance:zigbee2mqtt2',
      'device:zigbee2mqtt2/PC/TV Wohnzimmer', 'device:zigbee2mqtt2/Window']) assert.ok(h.context.nodes.get(ident));
  assert.equal(h.context.nodes.get('device:zigbee2mqtt2/PC'), undefined);
  assert.equal(h.context.nodes.get('topic:stat/plug/STATUS'), undefined);
  assert.ok(h.context.edges.get('instance:zigbee2mqtt2>device:zigbee2mqtt2/Window'));
  assert.equal(h.context.nodes.get('system:$SYS'), undefined);
});

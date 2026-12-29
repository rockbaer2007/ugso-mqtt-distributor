const test = require('node:test');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');
const path = require('node:path');

function harness() {
  const socketEvents = new Map(), events = new Map();
  const context = {
    socket: {on: (name, fn) => socketEvents.set(name, fn)},
    CustomEvent: class {constructor(type) { this.type = type; }},
    addEventListener(name, fn) { if (!events.has(name)) events.set(name, []); events.get(name).push(fn); },
    dispatchEvent(event) { for (const fn of events.get(event.type) || []) fn(event); },
  };
  context.window = context;
  context.messageListComponent = () => ({messages: [], async loadMessages() {},
    init() { context.addEventListener('mqtt-message', event => this.messages.unshift({...event.detail})); }});
  vm.createContext(context);
  vm.runInContext(fs.readFileSync(path.join(__dirname, '../distributor/static/mqttui-formatter.js'), 'utf8'), context);
  const component = context.messageListComponent(); component.init();
  return {component, raw: detail => context.dispatchEvent({type: 'mqtt-message', detail}),
    transform: message => socketEvents.get('mqtt_message_transformed')(message)};
}
const raw = {broker_id: 1, topic: 'test/json', timestamp: 'now', payload: '{"on":true}'};
const transformed = {...raw, display_payload: '{\n  "on": true\n}', formatted_by: 'json_formatter'};

test('formatter result before or after raw message only annotates display fields', () => {
  for (const resultFirst of [true, false]) {
    const h = harness();
    if (resultFirst) { h.transform(transformed); h.raw(raw); }
    else { h.raw(raw); h.transform(transformed); }
    assert.equal(h.component.messages[0].payload, raw.payload);
    assert.equal(h.component.messages[0].display_payload, transformed.display_payload);
    assert.equal(raw.display_payload, undefined);
  }
});

test('transform does not cross broker, time or raw-payload boundaries', () => {
  const h = harness(); h.transform(transformed);
  for (const changed of [{broker_id: 2}, {timestamp: 'later'}, {payload: '{}'}]) {
    h.raw({...raw, ...changed});
    assert.equal(h.component.messages[0].display_payload, undefined);
  }
});

test('invalid formatter events ignored and display cache bounded', () => {
  const h = harness(); h.transform({...transformed, formatted_by: 'unknown'}); h.raw(raw);
  assert.equal(h.component.messages[0].display_payload, undefined);
  h.transform({...transformed, display_payload: 'x'.repeat(262145)}); h.raw(raw);
  assert.equal(h.component.messages[0].display_payload, undefined);
  for (let i = 0; i < 101; i++) h.transform({...transformed, timestamp: String(i)});
  h.raw({...raw, timestamp: '0'});
  assert.equal(h.component.messages[0].display_payload, undefined);
});

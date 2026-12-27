const assert = require('node:assert/strict');
const test = require('node:test');
const vm = require('node:vm');
const fs = require('node:fs');
const path = require('node:path');

test('live status updates preserve form drafts and replace stale online status after errors', async () => {
  const all = [];
  class Element {
    constructor(id) { this.id = id; this.value = ''; this.dataset = {}; this.children = []; this.handlers = {}; this.textContent = ''; this.classList = {toggle() {}}; all.push(this); }
    append(...children) { this.children.push(...children); }
    replaceChildren() { this.children = []; }
    addEventListener(event, handler) { this.handlers[event] = handler; }
  }
  const elements = new Map();
  const html = fs.readFileSync(path.join(__dirname, '../distributor/templates/index.html'), 'utf8');
  for (const match of html.matchAll(/\bid="([^"]+)"/g)) elements.set(match[1], new Element(match[1]));
  let failing = false;
  const posts = [];
  const response = {
    csrf: 'token', active: true,
    settings: {name: 'Saved name', bind: '192.168.10.8', network: '192.168.10.0/24', mqtt_port: 1883, web_port: 8080},
    users: [{name: 'garage', enabled: true, connection_status: 'connected', connection_count: 2,
      connection_count_complete: true, clients: [{client_id: '<img src=x>', address: '192.168.10.20'}]}],
    discovery: {connected: true, error: '', values: [{id: 'test-value', source_user: 'garage', topic: 'ioBroker/Test', path: [],
      last_value: '42', published: false, settings: {name: 'Test value', enabled: true}}]},
    bridges: [{id: 'a'.repeat(24), name: 'Test target', host: '192.168.10.197', port: 1883,
      username: 'mqtt', enabled: true, discovery: true, protocol: 'mqttv50', topics: ['zigbee2mqtt/#'],
      connection_status: 'connected'}], connections: {available: true, complete: true, updated_at: '2026-12-27T12:00:00Z'}
  };
  const context = vm.createContext({
    document: {
      visibilityState: 'visible', addEventListener() {},
      getElementById: id => { assert.ok(elements.has(id), `Missing UI element: ${id}`); return elements.get(id); },
      createElement: () => new Element(),
      querySelectorAll: selector => selector === '[data-mqtt-user]' ? all.filter(x => x.dataset.mqttUser)
        : selector === '[data-bridge-id]' ? all.filter(x => x.dataset.bridgeId)
        : selector === '[data-discovery-id]' ? all.filter(x => x.dataset.discoveryId) : []
    },
    fetch: async (url, options) => {
      if (failing) throw new Error('offline');
      const message = options?.body ? JSON.parse(options.body) : null;
      if (message) posts.push(message);
      if (message?.action === 'import_preview') return {ok: true, json: async () => ({token: 'checked-token', message: 'Preview only',
        preview: {users: {added: ['new'], changed: []}, bridges: {added: [], changed: []}, discovery: {added: 0, changed: 0}, settings: ['<img src=x>'], broker_restart: false}})};
      return {ok: true, json: async () => JSON.parse(JSON.stringify(response))};
    },
    setInterval() {}, setTimeout() {}, URL, location: {hostname: '192.168.10.8'}, confirm: () => false
  });
  vm.runInContext(fs.readFileSync(path.join(__dirname, '../distributor/static/app.js'), 'utf8'), context);
  await new Promise(resolve => setImmediate(resolve));
  const badge = all.find(x => x.dataset.mqttUser === 'garage');
  assert.equal(badge.dataset.status, 'connected');
  assert.match(badge.textContent, /2 Clients/);
  assert.match(badge.textContent, /<img src=x>/); // Rendered as textContent, never parsed as HTML.
  const bridgeBadge = all.find(x => x.dataset.bridgeId);
  assert.equal(bridgeBadge.dataset.status, 'connected');
  elements.get('server-name').value = 'Unsaved server draft';
  elements.get('bridge-host').value = '192.168.10.197';
  elements.get('value-name').value = 'Unsaved discovery draft';
  response.discovery.values[0].published = true;
  response.discovery.values[0].last_value = '43';
  response.users[0].connection_status = 'disconnected';
  response.users[0].clients = [];
  response.bridges[0].connection_status = 'disconnected';
  await context.pollConnections();
  assert.equal(badge.dataset.status, 'disconnected');
  assert.equal(bridgeBadge.dataset.status, 'disconnected');
  assert.equal(elements.get('server-name').value, 'Unsaved server draft');
  assert.equal(elements.get('bridge-host').value, '192.168.10.197');
  assert.equal(elements.get('value-name').value, 'Unsaved discovery draft');
  assert.match(all.find(x => x.dataset.discoveryId === 'test-value').textContent, /43 · Discovery gesendet/);
  elements.get('import-file').files = [{size: 50, text: async () => '{"fixture":"export"}'}];
  await elements.get('import-check').handlers.click();
  assert.equal(elements.get('import-preview').hidden, false);
  assert.match(elements.get('import-summary').textContent, /1 neu/);
  assert.match(elements.get('import-summary').textContent, /<img src=x>/); // Preview names stay text.
  assert.deepEqual(posts.map(p => p.action), ['import_preview']);
  elements.get('import-apply').handlers.click(); // Confirmation cancelled.
  assert.deepEqual(posts.map(p => p.action), ['import_preview']);
  elements.get('import-file').handlers.change();
  assert.equal(elements.get('import-preview').hidden, true);
  elements.get('import-apply').handlers.click();
  assert.deepEqual(posts.map(p => p.action), ['import_preview']);
  failing = true;
  await context.pollConnections();
  assert.equal(badge.dataset.status, 'unknown');
  assert.match(badge.textContent, /unbekannt/);
  assert.equal(bridgeBadge.dataset.status, 'unknown');
});

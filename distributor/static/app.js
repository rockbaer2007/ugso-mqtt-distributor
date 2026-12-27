'use strict';
let state;
let busy = false;
let polling = false;
let pendingImport = null;
const el = id => document.getElementById(id);
function status(message, error = false) {
  el('status').textContent = message;
  el('status').classList.toggle('error', error);
}
function setBusy(value) {
  busy = value;
  document.querySelectorAll('button').forEach(button => { button.disabled = value; });
}
async function request(path, message) {
  const options = message ? {method: 'POST', headers: {'Content-Type': 'application/json', 'X-CSRF-Token': state.csrf}, body: JSON.stringify(message)} : {};
  const response = await fetch(path, {...options, credentials: 'same-origin', cache: 'no-store'});
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.error || `Anfrage fehlgeschlagen (${response.status}). Seite neu laden.`);
  return data;
}
async function load() {
  state = await request('/api/state');
  const s = state.settings;
  el('server-name').value = s.name;
  el('mqtt-port').value = s.mqtt_port;
  el('web-port').value = s.web_port;
  el('network').textContent = `Adresse ${s.bind} · Freigegebenes Netz ${s.network}`;
  el('address').textContent = `MQTT: ${s.bind}:${s.mqtt_port}`;
  el('broker').textContent = state.active ? 'MQTT-Broker läuft' : 'MQTT-Broker ist nicht bereit';
  el('dot').classList.toggle('active', state.active);
  connectionTime(state.connections);
  const users = el('users');
  users.replaceChildren();
  if (!state.users.length) users.textContent = 'Noch kein MQTT-Zugang. Lege oben den ersten Benutzer an.';
  for (const user of state.users) {
    const row = document.createElement('div'); row.className = 'user user-account';
    const info = document.createElement('div');
    const title = document.createElement('strong'); title.textContent = `${user.name} · ${user.enabled ? 'Zugang aktiviert' : 'Zugang deaktiviert'} · Lesen / Schreiben${user.source_type === 'iobroker' ? ' · ioBroker (' + user.topic_prefix + '/#)' : ''}`;
    const live = document.createElement('p'); live.className = 'connection-status'; live.dataset.mqttUser = user.name;
    connectionBadge(live, user); info.append(title);
    const actions = document.createElement('div'); actions.className = 'actions';
    const edit = document.createElement('button'); edit.textContent = 'Bearbeiten';
    edit.addEventListener('click', () => { el('username').value = user.name; el('password').value = ''; el('enabled').checked = user.enabled;
      el('source-type').value = user.source_type || 'standard'; el('source-prefix').value = user.topic_prefix || '';
      el('source-discovery').checked = user.discovery_enabled || false; el('source-discovery-prefix').value = user.discovery_prefix || 'homeassistant';
      sourceOptions(); el('username').focus(); });
    const remove = document.createElement('button'); remove.textContent = 'Entfernen'; remove.className = 'danger';
    remove.addEventListener('click', () => { if (confirm(`MQTT-Zugang „${user.name}“ entfernen? Zugehörige Clients verlieren den Zugriff.`)) change({action: 'user_delete', name: user.name}); });
    actions.append(edit, remove); row.append(info, live, actions); users.append(row);
  }
  const bridges = el('bridges'); bridges.replaceChildren();
  if (!state.bridges?.length) bridges.textContent = 'Noch keine Ausgangsverbindung eingerichtet.';
  for (const target of state.bridges || []) {
    const row = document.createElement('div'); row.className = 'user';
    const text = document.createElement('div');
    const title = document.createElement('strong'); title.textContent = `${target.name} · ${target.host}:${target.port}`;
    const details = document.createElement('p'); details.className = 'muted';
    details.textContent = `${target.enabled ? 'Verbindung aktiviert' : 'Deaktiviert'} · ${target.protocol === 'mqttv50' ? 'MQTT 5' : 'MQTT 3.1.1'} · HA-Discovery ${target.discovery ? 'Ein' : 'Aus'} · Zigbee-Rückweg ${target.zigbee_safe !== false ? 'nur Befehle' : 'alle Daten'} · Benutzer ${target.username} · Topics: ${target.topics.join(', ')}`;
    const note = document.createElement('p'); note.className = 'connection-status'; note.dataset.bridgeId = target.id;
    bridgeBadge(note, target);
    text.append(title, details, note);
    const actions = document.createElement('div'); actions.className = 'actions';
    const edit = document.createElement('button'); edit.textContent = 'Bearbeiten';
    edit.addEventListener('click', () => editBridge(target));
    const remove = document.createElement('button'); remove.textContent = 'Entfernen'; remove.className = 'danger';
    remove.addEventListener('click', () => { if (confirm(`Ausgang „${target.name}“ entfernen? Bereits weitergeleitete Daten am Ziel bleiben erhalten.`)) change({action: 'bridge_delete', id: target.id}); });
    actions.append(edit, remove); row.append(text, actions); bridges.append(row);
  }
  renderDiscovery(state);
}
function sourceOptions() { el('source-options').hidden = el('source-type').value !== 'iobroker'; }
function discoveryOptions() {
  const component = el('value-component').value;
  el('value-control-options').hidden = !['switch', 'number'].includes(component);
  el('value-binary-options').hidden = !['binary_sensor', 'switch'].includes(component);
  el('value-number-options').hidden = component !== 'number';
}
function discoveryValueText(value) {
  return `${value.topic}${value.path.length ? ' · JSON: ' + value.path.join('.') : ''} · ${value.last_value} · ${value.published ? 'Discovery gesendet' : value.settings.enabled ? 'Discovery ausgewählt / wartet auf Freigabe oder MQTT' : 'Discovery aus'}`;
}
function renderDiscovery(current, refreshList = true) {
  const snapshot = current.discovery || {values: [], connected: false, error: ''};
  el('discovery-status').textContent = `${snapshot.connected ? 'Discovery-Dienst verbunden' : 'Discovery-Dienst wartet auf MQTT'} · ${snapshot.values.length}/500 erkannte Werte${snapshot.error ? ' · ' + snapshot.error : ''}`;
  if (!refreshList) {
    document.querySelectorAll('[data-discovery-id]').forEach(node => {
      const value = snapshot.values.find(value => value.id === node.dataset.discoveryId);
      if (value) node.textContent = discoveryValueText(value);
    });
    return;
  }
  const selector = el('discovery-source-filter');
  const selected = selector.value;
  selector.replaceChildren();
  const all = document.createElement('option'); all.value = ''; all.textContent = 'Alle Quellen'; selector.append(all);
  for (const user of current.users.filter(user => user.source_type === 'iobroker')) {
    const option = document.createElement('option'); option.value = user.name; option.textContent = user.name; selector.append(option);
  }
  selector.value = selected;
  const list = el('discovery-values'); list.replaceChildren();
  const values = snapshot.values.filter(value => !selector.value || value.source_user === selector.value);
  if (!values.length) list.textContent = 'Noch keine Werte dieser Quelle empfangen. Quelle und Topic-Präfix prüfen, dann eine Nachricht senden.';
  for (const value of values) {
    const row = document.createElement('div'); row.className = 'user';
    const text = document.createElement('div');
    const title = document.createElement('strong'); title.textContent = `${value.source_user} · ${value.settings.name}`;
    const detail = document.createElement('p'); detail.className = 'muted';
    detail.dataset.discoveryId = value.id;
    detail.textContent = discoveryValueText(value);
    const edit = document.createElement('button'); edit.textContent = 'Discovery bearbeiten'; edit.addEventListener('click', () => editDiscovery(value));
    text.append(title, detail); row.append(text, edit); list.append(row);
  }
}
function editDiscovery(value) {
  el('discovery-id').value = value.id;
  el('discovery-topic').textContent = `${value.topic}${value.path.length ? ' · JSON: ' + value.path.join('.') : ''} · ID: ${value.unique_id}`;
  const spec = value.settings;
  el('value-enabled').checked = spec.enabled;
  for (const [field, key] of Object.entries({'name': 'name', 'component': 'component', 'unit': 'unit', 'device-class': 'device_class',
    'state-class': 'state_class', 'command-topic': 'command_topic', 'payload-on': 'payload_on', 'payload-off': 'payload_off', 'min': 'min', 'max': 'max', 'step': 'step'})) el('value-' + field).value = spec[key];
  discoveryOptions(); el('discovery-editor').hidden = false;
  el('discovery-editor').scrollIntoView({behavior: 'smooth', block: 'start'});
}
function bridgeBadge(node, target) {
  const status = target?.connection_status || 'unknown';
  node.dataset.status = status;
  node.textContent = ({connected: '● Verbunden · MQTT-Anmeldung bestätigt', disconnected: '○ Nicht verbunden',
    disabled: '○ Zielverbindung deaktiviert', unknown: '? Verbindungsstatus unbekannt'})[status] || '? Verbindungsstatus unbekannt';
}
function connectionBadge(node, user) {
  const status = user?.connection_status || 'unknown';
  node.dataset.status = status;
  if (status === 'connected') {
    const count = `${user.connection_count_complete ? '' : 'Mindestens '}${user.connection_count}`;
    node.textContent = `● Verbunden · ${count} ${user.connection_count === 1 ? 'Client' : 'Clients'} · ${user.clients.map(client => `${client.client_id} (${client.address})`).join(', ')}${user.clients_truncated ? ' · Weitere verbunden' : ''}`;
  } else {
    node.textContent = status === 'disconnected' ? '○ Nicht verbunden' : '? Status unbekannt';
  }
}
function connectionTime(snapshot) {
  el('connections-updated').textContent = snapshot?.available
    ? `Live-Status geprüft: ${new Date(snapshot.updated_at).toLocaleTimeString()}${snapshot.complete ? '' : ' · Nicht alle TCP-Verbindungen sind einem Benutzer zuordenbar.'}`
    : 'Live-Status derzeit nicht verfügbar. Zugang aktiviert ist keine Verbindungsbestätigung.';
}
async function pollConnections() {
  if (busy || polling || !state || document.visibilityState === 'hidden') return;
  polling = true;
  try {
    const current = await request('/api/state');
    state.csrf = current.csrf;
    state.discovery = current.discovery;
    renderDiscovery(current, false);
    el('broker').textContent = current.active ? 'MQTT-Broker läuft' : 'MQTT-Broker ist nicht bereit';
    el('dot').classList.toggle('active', current.active);
    connectionTime(current.connections);
    document.querySelectorAll('[data-mqtt-user]').forEach(node => connectionBadge(node, current.users.find(user => user.name === node.dataset.mqttUser)));
    document.querySelectorAll('[data-bridge-id]').forEach(node => bridgeBadge(node, current.bridges.find(target => target.id === node.dataset.bridgeId)));
  } catch (error) {
    connectionTime(null);
    document.querySelectorAll('[data-mqtt-user]').forEach(node => connectionBadge(node, null));
    document.querySelectorAll('[data-bridge-id]').forEach(node => bridgeBadge(node, null));
  } finally { polling = false; }
}
function editBridge(target) {
  el('bridge-heading').textContent = target ? 'MQTT-Ziel bearbeiten' : 'MQTT-Ziel anlegen';
  el('bridge-id').value = target?.id || '';
  el('bridge-name').value = target?.name || '';
  el('bridge-host').value = target?.host || '';
  el('bridge-port').value = target?.port || 1883;
  el('bridge-user').value = target?.username || '';
  el('bridge-password').value = '';
  el('bridge-enabled').checked = target?.enabled ?? true;
  el('bridge-discovery').checked = target?.discovery ?? true;
  el('bridge-zigbee-safe').checked = target?.zigbee_safe ?? true;
  el('bridge-prefix').value = target?.discovery_prefix || 'homeassistant';
  el('bridge-topics').value = (target?.topics || ['zigbee2mqtt/#']).join('\n');
  el('bridge-protocol').value = target?.protocol || 'mqttv311';
  el('bridge-preset').value = target ? 'other' : 'ha';
  el('bridge-editor').scrollIntoView({behavior: 'smooth', block: 'start'});
  el('bridge-name').focus({preventScroll: true});
}
async function change(message) {
  if (busy) return;
  setBusy(true); status('Wird gesichert und übernommen …');
  try {
    const result = await request('/api/change', message);
    if (message.action === 'config_import') clearImport();
    el('password').value = '';
    el('bridge-password').value = '';
    if (message.action === 'bridge_save' || message.action === 'bridge_delete') {
      el('bridge-id').value = '';
      el('bridge-form').reset();
      el('bridge-heading').textContent = 'MQTT-Ziel anlegen';
    }
    if (result.redirect) {
      const target = new URL(result.redirect);
      if (target.hostname !== location.hostname || target.protocol !== 'http:') throw new Error('Unerwartete Zieladresse. Neue Adresse manuell öffnen.');
      status(`${result.message} Neue Webadresse: ${result.redirect}`);
      setTimeout(() => { location.href = target.href; }, 5000);
      return;
    }
    await load(); status(`${result.message} Sicherung: ${result.backup}`);
  } catch (error) { status(error.message, true); }
  finally { setBusy(false); }
}
el('settings-form').addEventListener('submit', event => { event.preventDefault(); if (!state) return; change({action: 'settings', settings: {...state.settings, name: el('server-name').value, mqtt_port: Number(el('mqtt-port').value), web_port: Number(el('web-port').value)}}); });
el('user-form').addEventListener('submit', event => { event.preventDefault(); if (!state) return; change({action: 'user_save', name: el('username').value, password: el('password').value, enabled: el('enabled').checked,
  source_type: el('source-type').value, topic_prefix: el('source-prefix').value, discovery_enabled: el('source-discovery').checked, discovery_prefix: el('source-discovery-prefix').value}); });
el('source-type').addEventListener('change', sourceOptions);
el('value-component').addEventListener('change', discoveryOptions);
el('discovery-cancel').addEventListener('click', () => { el('discovery-editor').hidden = true; });
el('discovery-source-filter').addEventListener('change', () => renderDiscovery(state));
el('discovery-refresh').addEventListener('click', async () => { try { await load(); status('Werteliste aktualisiert.'); } catch (error) { status(error.message, true); } });
el('discovery-form').addEventListener('submit', event => {
  event.preventDefault();
  const settings = {enabled: el('value-enabled').checked};
  for (const [field, key] of Object.entries({'name': 'name', 'component': 'component', 'unit': 'unit', 'device-class': 'device_class',
    'state-class': 'state_class', 'command-topic': 'command_topic', 'payload-on': 'payload_on', 'payload-off': 'payload_off'})) settings[key] = el('value-' + field).value;
  for (const key of ['min', 'max', 'step']) settings[key] = Number(el('value-' + key).value);
  change({action: 'discovery_save', id: el('discovery-id').value, settings});
});
el('backup').addEventListener('click', () => change({action: 'backup'}));
el('new-bridge').addEventListener('click', () => editBridge(null));
el('bridge-cancel').addEventListener('click', () => editBridge(null));
el('bridge-preset').addEventListener('change', () => { el('bridge-discovery').checked = el('bridge-preset').value === 'ha'; });
el('bridge-form').addEventListener('submit', event => {
  event.preventDefault(); if (!state) return;
  change({action: 'bridge_save', id: el('bridge-id').value, password: el('bridge-password').value,
    bridge: {name: el('bridge-name').value, host: el('bridge-host').value, port: Number(el('bridge-port').value),
      username: el('bridge-user').value, enabled: el('bridge-enabled').checked,
      discovery: el('bridge-discovery').checked, discovery_prefix: el('bridge-prefix').value, zigbee_safe: el('bridge-zigbee-safe').checked,
      protocol: el('bridge-protocol').value, topics: el('bridge-topics').value.split(/\r?\n/).map(x => x.trim()).filter(Boolean)}});
});
function clearImport() {
  pendingImport = null;
  el('import-preview').hidden = true;
  el('import-file').value = '';
}
el('export-settings').addEventListener('click', async () => {
  if (busy || !state) return;
  setBusy(true);
  try {
    const response = await fetch('/api/export', {method: 'POST', credentials: 'same-origin', cache: 'no-store',
      headers: {'Content-Type': 'application/json', 'X-CSRF-Token': state.csrf}, body: '{}'});
    if (!response.ok) throw new Error('Export fehlgeschlagen. Seite neu laden und erneut versuchen.');
    const url = URL.createObjectURL(await response.blob());
    const link = document.createElement('a'); link.href = url;
    link.download = `ugso-mqtt-settings-${new Date().toISOString().slice(0, 10)}.json`;
    link.click(); setTimeout(() => URL.revokeObjectURL(url), 1000);
    status('Einstellungen exportiert. Datei enthält Zugangsdaten und Passworthashes; geschützt aufbewahren.');
  } catch (error) { status(error.message, true); }
  finally { setBusy(false); }
});
el('import-file').addEventListener('change', () => { pendingImport = null; el('import-preview').hidden = true; });
el('import-check').addEventListener('click', async () => {
  if (busy || !state) return;
  pendingImport = null; el('import-preview').hidden = true;
  const file = el('import-file').files?.[0];
  if (!file) return status('Bitte zuerst eine exportierte JSON-Datei auswählen.', true);
  if (file.size > 2 * 1024 * 1024) return status('Die Datei darf höchstens 2 MiB groß sein.', true);
  setBusy(true);
  try {
    const document = JSON.parse(await file.text());
    const result = await request('/api/change', {action: 'import_preview', document});
    const p = result.preview;
    el('import-summary').textContent = `Benutzer: ${p.users.added.length} neu, ${p.users.changed.length} geändert. ` +
      `Ziele: ${p.bridges.added.length} neu, ${p.bridges.changed.length} geändert. ` +
      `Discovery-Werte: ${p.discovery.added} neu, ${p.discovery.changed} geändert. ` +
      `Serverfelder: ${p.settings.join(', ') || 'unverändert'}. ` +
      (p.broker_restart ? 'MQTT-Port wird geändert; alle Clients verbinden sich neu. ' : 'Kein zentraler Broker-Neustart. ') +
      (p.web_restart ? 'Webdienst startet neu. ' : '') + result.message;
    pendingImport = {document, token: result.token};
    el('import-preview').hidden = false;
    status('Import geprüft. Noch keine Einstellungen geändert.');
  } catch (error) { status(error instanceof SyntaxError ? 'Keine gültige JSON-Datei.' : error.message, true); }
  finally { setBusy(false); }
});
el('import-cancel').addEventListener('click', clearImport);
el('import-apply').addEventListener('click', () => {
  if (pendingImport && confirm('Geprüfte Einstellungen übernehmen? Bestehende gleichnamige Einträge werden aktualisiert. Vorher wird automatisch gesichert.'))
    change({action: 'config_import', ...pendingImport});
});
el('refresh').addEventListener('click', async () => { setBusy(true); try { await load(); status('Aktualisiert.'); } catch (error) { status(error.message, true); } finally { setBusy(false); } });
load().then(() => status('Bereit.')).catch(error => status(error.message, true));
setInterval(pollConnections, 5000);
document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'visible') pollConnections(); });

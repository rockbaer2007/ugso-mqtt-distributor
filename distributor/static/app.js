'use strict';
let state;
let busy = false;
let polling = false;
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
    const title = document.createElement('strong'); title.textContent = `${user.name} · ${user.enabled ? 'Zugang aktiviert' : 'Zugang deaktiviert'} · Lesen / Schreiben`;
    const live = document.createElement('p'); live.className = 'connection-status'; live.dataset.mqttUser = user.name;
    connectionBadge(live, user); info.append(title);
    const actions = document.createElement('div'); actions.className = 'actions';
    const edit = document.createElement('button'); edit.textContent = 'Bearbeiten';
    edit.addEventListener('click', () => { el('username').value = user.name; el('password').value = ''; el('enabled').checked = user.enabled; el('username').focus(); });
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
    details.textContent = `${target.enabled ? 'Verbindung aktiviert' : 'Deaktiviert'} · ${target.protocol === 'mqttv50' ? 'MQTT 5' : 'MQTT 3.1.1'} · HA-Discovery ${target.discovery ? 'Ein' : 'Aus'} · Beide Richtungen · Benutzer ${target.username} · Topics: ${target.topics.join(', ')}`;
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
el('user-form').addEventListener('submit', event => { event.preventDefault(); if (!state) return; change({action: 'user_save', name: el('username').value, password: el('password').value, enabled: el('enabled').checked}); });
el('backup').addEventListener('click', () => change({action: 'backup'}));
el('new-bridge').addEventListener('click', () => editBridge(null));
el('bridge-cancel').addEventListener('click', () => editBridge(null));
el('bridge-preset').addEventListener('change', () => { el('bridge-discovery').checked = el('bridge-preset').value === 'ha'; });
el('bridge-form').addEventListener('submit', event => {
  event.preventDefault(); if (!state) return;
  change({action: 'bridge_save', id: el('bridge-id').value, password: el('bridge-password').value,
    bridge: {name: el('bridge-name').value, host: el('bridge-host').value, port: Number(el('bridge-port').value),
      username: el('bridge-user').value, enabled: el('bridge-enabled').checked,
      discovery: el('bridge-discovery').checked, discovery_prefix: el('bridge-prefix').value,
      protocol: el('bridge-protocol').value, topics: el('bridge-topics').value.split(/\r?\n/).map(x => x.trim()).filter(Boolean)}});
});
el('refresh').addEventListener('click', async () => { setBusy(true); try { await load(); status('Aktualisiert.'); } catch (error) { status(error.message, true); } finally { setBusy(false); } });
load().then(() => status('Bereit.')).catch(error => status(error.message, true));
setInterval(pollConnections, 5000);
document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'visible') pollConnections(); });

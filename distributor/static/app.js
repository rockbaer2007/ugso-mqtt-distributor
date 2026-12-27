'use strict';
let state;
let busy = false;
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
  const users = el('users');
  users.replaceChildren();
  if (!state.users.length) users.textContent = 'Noch kein MQTT-Zugang. Lege oben den ersten Benutzer an.';
  for (const user of state.users) {
    const row = document.createElement('div'); row.className = 'user';
    const title = document.createElement('strong'); title.textContent = `${user.name} · ${user.enabled ? 'Aktiv' : 'Deaktiviert'} · Lesen / Schreiben`;
    const actions = document.createElement('div'); actions.className = 'actions';
    const edit = document.createElement('button'); edit.textContent = 'Bearbeiten';
    edit.addEventListener('click', () => { el('username').value = user.name; el('password').value = ''; el('enabled').checked = user.enabled; el('username').focus(); });
    const remove = document.createElement('button'); remove.textContent = 'Entfernen'; remove.className = 'danger';
    remove.addEventListener('click', () => { if (confirm(`MQTT-Zugang „${user.name}“ entfernen? Zugehörige Clients verlieren den Zugriff.`)) change({action: 'user_delete', name: user.name}); });
    actions.append(edit, remove); row.append(title, actions); users.append(row);
  }
}
async function change(message) {
  if (busy) return;
  setBusy(true); status('Wird gesichert und übernommen …');
  try {
    const result = await request('/api/change', message);
    el('password').value = '';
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
el('refresh').addEventListener('click', async () => { setBusy(true); try { await load(); status('Aktualisiert.'); } catch (error) { status(error.message, true); } finally { setBusy(false); } });
load().then(() => status('Bereit.')).catch(error => status(error.message, true));

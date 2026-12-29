/* UGSo graph overlay for pinned MQTTUI. Only display settings; no MQTT writes. */
(() => {
  'use strict';
  const KEY = 'ugso-mqttui-graph-v1';
  const defaults = Object.freeze({nodeSize: 9, brokerSize: 18, fontSize: 14,
    spacing: 170, maxNodes: 400, layout: 'tree', view: 'devices', animation: false,
    physics: false, prefix: '', showSys: false, showDiscovery: false});
  const bounds = {nodeSize: [4, 30], brokerSize: [8, 50], fontSize: [8, 24],
    spacing: [70, 400], maxNodes: [50, 1500]};
  function normalize(value) {
    const result = {...defaults};
    if (!value || typeof value !== 'object') return result;
    for (const [key, [min, max]] of Object.entries(bounds)) {
      const number = Number(value[key]);
      if (Number.isFinite(number)) result[key] = Math.max(min, Math.min(max, Math.round(number)));
    }
    result.layout = value.layout === 'free' ? 'free' : 'tree';
    result.view = value.view === 'topics' ? 'topics' : 'devices';
    result.animation = value.animation === true;
    result.physics = value.physics === true;
    result.showSys = value.showSys === true;
    result.showDiscovery = value.showDiscovery === true;
    if (typeof value.prefix === 'string') result.prefix = value.prefix.trim().slice(0, 256).replace(/\/#$/, '').replace(/\/$/, '');
    return result;
  }
  let settings = {...defaults};
  try { settings = normalize(JSON.parse(localStorage.getItem(KEY))); } catch (_) { /* defaults */ }
  const topics = new Set();
  let rebuilding = null;
  let pulseTimer = null;
  let pulseNodes = new Set();
  let pulseEdges = new Set();
  let summary;
  let dialog;
  let toggles;
  function title(text) {
    const span = document.createElement('span');
    span.textContent = text;
    return span;
  }
  function matches(topic) {
    if (!settings.showSys && (topic === '$SYS' || topic.startsWith('$SYS/'))) return false;
    if (!settings.showDiscovery && (topic === 'homeassistant' || topic.startsWith('homeassistant/') ||
        topic === 'tasmota/discovery' || topic.startsWith('tasmota/discovery/'))) return false;
    return !settings.prefix || topic === settings.prefix || topic.startsWith(settings.prefix + '/');
  }
  function graphPath(topic) {
    const parts = topic.split('/');
    const item = (id, label, level, color = '#38bdf8') => ({id, label, level, color, title: title(topic), size: settings.nodeSize});
    if (settings.view === 'topics') return parts.map((part, index) =>
      item('topic:' + parts.slice(0, index + 1).join('/'), part || '(leer)', index + 1));
    if (parts[0] === '$SYS') return [item('system:$SYS', 'Brokerstatistik ($SYS)', 1, '#94a3b8')];
    if (parts[0] === 'homeassistant' || (parts[0] === 'tasmota' && parts[1] === 'discovery')) {
      return [item('discovery:' + parts[0], parts[0] + ' Discovery', 1, '#a78bfa')];
    }
    if (['tele', 'stat', 'cmnd'].includes(parts[0]) && parts[1]) {
      return [item('device:tasmota/' + parts[1], parts[1], 1)];
    }
    if (/^(zigbee2mqtt|zigbee[_-])/i.test(parts[0]) && parts.length > 1) {
      const instance = item('instance:' + parts[0], parts[0], 1, '#f59e0b');
      if (parts[1] === 'bridge') return [instance];
      // The shortest published parent topic preserves names containing '/'.
      let end = parts.length;
      for (let index = 2; index < parts.length; index++) {
        if (topics.has(parts.slice(0, index).join('/'))) { end = index; break; }
      }
      if (end === parts.length && parts.length > 2 &&
          /^(set|get|state|availability|temperature|humidity|battery|voltage|current|power|energy|linkquality|action|occupancy|contact|illuminance|update.*|child_lock|countdown|indicator_mode|power_outage_memory|switch_type_button)$/.test(parts.at(-1))) end--;
      const path = parts.slice(0, end).join('/');
      return [instance, item('device:' + path, parts.slice(1, end).join('/'), 2)];
    }
    // Unknown formats remain explicitly labelled topic groups, not invented devices.
    const group = parts.slice(0, 2).join('/');
    return [item('group:' + group, 'Topicgruppe: ' + group, 1, '#94a3b8')];
  }
  function options() {
    const tree = settings.layout === 'tree';
    return {
      autoResize: true,
      nodes: {shape: 'dot', size: settings.nodeSize, borderWidth: 1, shadow: false,
        font: {color: '#f8fafc', size: settings.fontSize, strokeWidth: 3, strokeColor: '#111827'}},
      edges: {width: 1, color: {color: '#64748b', inherit: false},
        smooth: false, arrows: {to: {enabled: false}}},
      layout: {improvedLayout: false, hierarchical: {enabled: tree, direction: 'LR',
        sortMethod: 'directed', levelSeparation: settings.spacing, nodeSpacing: settings.spacing,
        treeSpacing: settings.spacing, blockShifting: true, edgeMinimization: true}},
      physics: {enabled: !tree && settings.physics,
        stabilization: {enabled: !tree && settings.physics, iterations: 60},
        barnesHut: {springLength: settings.spacing, avoidOverlap: 1}},
      interaction: {dragNodes: true, dragView: true, zoomView: true, hover: true, tooltipDelay: 300}
    };
  }
  function info() {
    if (summary && typeof nodes !== 'undefined') {
      summary.textContent = `${nodes.length} Knoten · ${topics.size} bekannte Topics · Grenze ${settings.maxNodes}` +
        (nodes.length >= settings.maxNodes ? ' · Grafik begrenzt; Topic-Bereich eingrenzen.' : '') +
        ' · ' + (settings.view === 'devices' ? 'MQTT-Datenwege aus Topics; keine Funknetzkarte' : 'Topic-Ansicht') +
        ' · MQTT-Empfang unverändert · Grafik 0.1.11';
    }
  }
  function rebuild(fit = false) {
    rebuilding = null;
    if (typeof nodes === 'undefined' || !nodes || !network) return;
    if (pulseTimer !== null) clearTimeout(pulseTimer);
    pulseTimer = null;
    pulseNodes.clear(); pulseEdges.clear();
    const entries = [{id: 'broker', label: 'MQTT Broker', shape: 'hexagon',
      color: '#f59e0b', size: settings.brokerSize, level: 0}];
    const links = [];
    const ids = new Set(['broker']);
    for (const topic of [...topics].filter(matches).sort()) {
      let parent = 'broker';
      for (const entry of graphPath(topic)) {
        const ident = entry.id;
        if (!ids.has(ident)) {
          if (entries.length >= settings.maxNodes) break;
          ids.add(ident);
          entries.push(entry);
          links.push({id: parent + '>' + ident, from: parent, to: ident});
        }
        parent = ident;
      }
      if (entries.length >= settings.maxNodes) break;
    }
    network.setOptions({physics: {enabled: false}});
    edges.clear(); nodes.clear();
    nodes.add(entries); edges.add(links);
    if (typeof pinnedNodes !== 'undefined') pinnedNodes.clear();
    network.setOptions(options());
    if (settings.layout === 'free') {
      // Disabling a previous hierarchy must not leave every node on one line.
      nodes.update({id: 'broker', x: 0, y: 0});
      for (let index = 1; index < entries.length; index++) {
        const angle = index * 2.399963229728653;
        const radius = settings.spacing * Math.sqrt(index);
        nodes.update({id: entries[index].id,
          x: Math.cos(angle) * radius, y: Math.sin(angle) * radius});
      }
    }
    info();
    if (fit) network.fit({animation: false});
  }
  function schedule() {
    if (rebuilding === null) rebuilding = setTimeout(() => rebuild(false), 500);
  }
  function remember(topic) {
    if (typeof topic !== 'string' || topic.length > 1024 || topics.has(topic) || topics.size >= 10000) return false;
    topics.add(topic);
    return true;
  }
  // Never add to the CURRENT size: overlapping message pulses caused huge nodes.
  function clearPulse() {
    pulseTimer = null;
    for (const ident of pulseNodes) if (nodes.get(ident)) nodes.update({id: ident, borderWidth: 1});
    for (const ident of pulseEdges) if (edges.get(ident)) edges.update({id: ident, width: 1, color: {color: '#64748b'}});
    pulseNodes.clear(); pulseEdges.clear();
  }
  window.updateNetwork = message => {
    if (!message || typeof message.topic !== 'string') return;
    const added = remember(message.topic);
    if (typeof nodes === 'undefined' || !nodes || !network) return;
    if (added && matches(message.topic) && nodes.length < settings.maxNodes) schedule();
    if (!settings.animation || document.hidden || !matches(message.topic)) return;
    const path = graphPath(message.topic);
    const ident = path.at(-1).id;
    if (!nodes.get(ident)) return;
    pulseNodes.add(ident);
    nodes.update({id: ident, size: settings.nodeSize, borderWidth: 3});
    let parent = 'broker';
    for (const entry of path) {
      const child = entry.id;
      const edge = parent + '>' + child;
      if (edges.get(edge)) {
        pulseEdges.add(edge);
        edges.update({id: edge, width: 2, color: {color: '#22c55e'}});
      }
      parent = child;
    }
    // At most one timer for the entire graph, rather than one per edge/message.
    if (pulseTimer === null) pulseTimer = setTimeout(clearPulse, 250);
  };
  window.initNetwork = () => {
    if (network) return;
    nodes = new vis.DataSet(); edges = new vis.DataSet();
    network = new vis.Network(document.getElementById('network-visualization'), {nodes, edges}, options());
    network.on('doubleClick', event => {
      const ident = event.nodes && event.nodes[0];
      if (!ident || ident === 'broker') return;
      const node = nodes.get(ident);
      nodes.update({id: ident, fixed: !node.fixed});
    });
    rebuild(false);
  };
  function fields(value = settings) {
    for (const key of Object.keys(defaults)) {
      const input = dialog.querySelector(`[name="${key}"]`);
      if (input.type === 'checkbox') input.checked = value[key];
      else input.value = String(value[key]);
    }
  }
  function saveSettings(value) {
    settings = normalize(value);
    try { localStorage.setItem(KEY, JSON.stringify(settings)); } catch (_) { /* session-only */ }
    if (toggles) for (const key of ['showSys', 'showDiscovery']) {
      toggles.querySelector(`[data-setting="${key}"]`).checked = settings[key];
    }
    rebuild(true);
  }
  function controls() {
    if (document.getElementById('ugso-graph-open')) return;
    const full = document.getElementById('fullscreen-btn');
    if (!full) return;
    const button = document.createElement('button');
    button.id = 'ugso-graph-open'; button.type = 'button'; button.textContent = 'Grafik-Einstellungen';
    full.parentElement.prepend(button);
    const reset = document.getElementById('reset-nodes-btn');
    if (reset) reset.addEventListener('click', event => {
      event.stopImmediatePropagation(); rebuild(true);
    }, true);
    summary = document.createElement('p'); summary.id = 'ugso-graph-summary';
    const canvas = document.getElementById('network-visualization');
    canvas.parentElement.classList.add('ugso-flow-panel');
    canvas.parentElement.parentElement.classList.add('ugso-dashboard');
    const messages = document.getElementById('message-list');
    if (messages) messages.parentElement.classList.add('ugso-messages-panel');
    canvas.after(summary);
    toggles = document.createElement('div'); toggles.id = 'ugso-graph-toggles';
    toggles.innerHTML = '<label><input type="checkbox" data-setting="showSys"> $SYS anzeigen</label>' +
      '<label title="homeassistant/# und tasmota/discovery/#"><input type="checkbox" data-setting="showDiscovery"> Discovery anzeigen</label>';
    canvas.before(toggles);
    for (const key of ['showSys', 'showDiscovery']) {
      const checkbox = toggles.querySelector(`[data-setting="${key}"]`);
      checkbox.checked = settings[key];
      checkbox.addEventListener('change', () => saveSettings({...settings, [key]: checkbox.checked}));
    }
    dialog = document.createElement('dialog');
    dialog.id = 'ugso-graph-dialog'; dialog.setAttribute('aria-labelledby', 'ugso-graph-title');
    dialog.innerHTML = `<form id="ugso-graph-form"><h2 id="ugso-graph-title">Grafik-Einstellungen</h2>
      <div class="ugso-grid">
      <label>Punktgröße<input name="nodeSize" type="number" min="4" max="30" required></label>
      <label>Brokergröße<input name="brokerSize" type="number" min="8" max="50" required></label>
      <label>Schriftgröße<input name="fontSize" type="number" min="8" max="24" required></label>
      <label>Abstand<input name="spacing" type="number" min="70" max="400" required></label>
      <label>Anordnung<select name="layout"><option value="tree">Baum: links nach rechts</option><option value="free">Freie Anordnung</option></select></label>
      <label>Ansicht<select name="view"><option value="devices">Geräte und MQTT-Verbindungen</option><option value="topics">Topic-Baum</option></select></label>
      <label>Maximale Knoten<input name="maxNodes" type="number" min="50" max="1500" required></label>
      <label class="ugso-wide">Topic-Bereich (nur Grafik)<input name="prefix" maxlength="256" placeholder="Alle oder z. B. zigbee2mqtt2"></label>
      <label class="ugso-check"><input name="animation" type="checkbox">Meldungen hervorheben</label>
      <label class="ugso-check"><input name="physics" type="checkbox">Freie Anordnung bewegen</label>
      <label class="ugso-check"><input name="showSys" type="checkbox">$SYS anzeigen</label>
      <label class="ugso-check"><input name="showDiscovery" type="checkbox">Discovery anzeigen</label>
      </div><p>Die Auswahl verändert nur die Grafik. MQTT-Zugänge, Topics, Weiterleitungen und Geräte bleiben unverändert. Einstellungen werden in diesem Browser gespeichert.</p>
      <p id="ugso-graph-error" role="status"></p><div class="ugso-buttons"><button type="submit">Übernehmen</button><button type="button" id="ugso-graph-defaults">Standardwerte</button><button type="button" id="ugso-graph-close">Schließen</button></div></form>`;
    document.body.append(dialog);
    button.addEventListener('click', () => { fields(); dialog.querySelector('#ugso-graph-error').textContent = ''; dialog.showModal(); });
    dialog.querySelector('#ugso-graph-close').addEventListener('click', () => dialog.close());
    dialog.querySelector('#ugso-graph-defaults').addEventListener('click', () => fields(defaults));
    dialog.querySelector('form').addEventListener('submit', event => {
      event.preventDefault();
      const value = {};
      for (const key of Object.keys(defaults)) {
        const input = dialog.querySelector(`[name="${key}"]`);
        value[key] = input.type === 'checkbox' ? input.checked : input.value;
      }
      saveSettings(value); dialog.close();
    });
    info();
  }
  const originalApp = window.mqttuiApp;
  window.mqttuiApp = () => {
    const app = originalApp();
    const init = app.init;
    let initialized = false;
    app.init = function () {
      if (initialized) return;
      initialized = true;
      init.call(this);
      controls();
      fetch('/api/v1/topics').then(response => response.json()).then(envelope => {
        const data = envelope.data || envelope;
        for (const topic of data.topics || []) remember(topic.topic);
        rebuild(true);
      }).catch(() => { /* incoming messages still build the graph */ });
    };
    return app;
  };
})();

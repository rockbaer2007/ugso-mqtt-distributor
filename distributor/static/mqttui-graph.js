/* UGSo graph overlay for pinned MQTTUI. Only display settings; no MQTT writes. */
(() => {
  'use strict';
  const KEY = 'ugso-mqttui-graph-v1';
  const defaults = Object.freeze({nodeSize: 9, brokerSize: 18, fontSize: 14,
    spacing: 170, maxNodes: 400, layout: 'tree', animation: false, physics: false, prefix: ''});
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
    result.animation = value.animation === true;
    result.physics = value.physics === true;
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
  function title(text) {
    const span = document.createElement('span');
    span.textContent = text;
    return span;
  }
  function matches(topic) {
    return !settings.prefix || topic === settings.prefix || topic.startsWith(settings.prefix + '/');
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
        ' · MQTT-Empfang unverändert · Grafik 0.1.10';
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
      const parts = topic.split('/');
      let parent = 'broker';
      for (let index = 0; index < parts.length; index++) {
        const path = parts.slice(0, index + 1).join('/');
        const ident = 'topic:' + path;
        if (!ids.has(ident)) {
          if (entries.length >= settings.maxNodes) break;
          ids.add(ident);
          entries.push({id: ident, label: parts[index] || '(leer)', title: title(path),
            size: settings.nodeSize, level: index + 1, color: '#38bdf8'});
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
    const ident = 'topic:' + message.topic;
    if (!nodes.get(ident)) return;
    pulseNodes.add(ident);
    nodes.update({id: ident, size: settings.nodeSize, borderWidth: 3});
    const parts = message.topic.split('/');
    let parent = 'broker';
    for (let index = 0; index < parts.length; index++) {
      const child = 'topic:' + parts.slice(0, index + 1).join('/');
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
    dialog = document.createElement('dialog');
    dialog.id = 'ugso-graph-dialog'; dialog.setAttribute('aria-labelledby', 'ugso-graph-title');
    dialog.innerHTML = `<form id="ugso-graph-form"><h2 id="ugso-graph-title">Grafik-Einstellungen</h2>
      <div class="ugso-grid">
      <label>Punktgröße<input name="nodeSize" type="number" min="4" max="30" required></label>
      <label>Brokergröße<input name="brokerSize" type="number" min="8" max="50" required></label>
      <label>Schriftgröße<input name="fontSize" type="number" min="8" max="24" required></label>
      <label>Abstand<input name="spacing" type="number" min="70" max="400" required></label>
      <label>Anordnung<select name="layout"><option value="tree">Baum: links nach rechts</option><option value="free">Freie Anordnung</option></select></label>
      <label>Maximale Knoten<input name="maxNodes" type="number" min="50" max="1500" required></label>
      <label class="ugso-wide">Topic-Bereich (nur Grafik)<input name="prefix" maxlength="256" placeholder="Alle oder z. B. zigbee2mqtt2"></label>
      <label class="ugso-check"><input name="animation" type="checkbox">Meldungen hervorheben</label>
      <label class="ugso-check"><input name="physics" type="checkbox">Freie Anordnung bewegen</label>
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
      settings = normalize(value);
      try { localStorage.setItem(KEY, JSON.stringify(settings)); } catch (_) { /* session-only */ }
      rebuild(true); dialog.close();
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

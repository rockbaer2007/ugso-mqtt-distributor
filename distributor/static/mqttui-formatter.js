/* Display metadata only: no MQTT publishing and no replacement of raw payloads. */
(() => {
  'use strict';
  const cache = new Map();
  const key = message => JSON.stringify([String(message.broker_id ?? null), message.topic, message.timestamp]);
  const apply = message => {
    const formatted = cache.get(key(message));
    if (formatted && formatted.payload === message.payload) {
      message.display_payload = formatted.display_payload;
      message.formatted_by = 'json_formatter';
    }
  };
  socket.on('mqtt_message_transformed', message => {
    if (!message || typeof message.display_payload !== 'string' ||
        message.display_payload.length > 262144 || message.formatted_by !== 'json_formatter') return;
    cache.delete(key(message)); cache.set(key(message), message);
    while (cache.size > 100) cache.delete(cache.keys().next().value);
    window.dispatchEvent(new CustomEvent('mqtt-display-formatted'));
  });
  const original = window.messageListComponent;
  window.messageListComponent = () => {
    const component = original();
    const init = component.init;
    const load = component.loadMessages;
    component.loadMessages = async function (...args) {
      await load.apply(this, args);
      this.messages.forEach(apply);
    };
    component.init = function () {
      init.call(this);
      window.addEventListener('mqtt-display-formatted', () => this.messages.forEach(apply));
      window.addEventListener('mqtt-message', () => this.messages.forEach(apply));
    };
    return component;
  };
})();

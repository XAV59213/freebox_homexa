// Panneau Freebox Homexa : découverte, rendu, langues, thème et actions. Aucun appel HA réel.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

class FakeElement {
  constructor(tag) {
    this.tagName = String(tag || "div").toUpperCase();
    this.children = [];
    this.dataset = {};
    this.style = {};
    this.attributes = {};
    this._listeners = {};
    this._html = "";
    this.value = "";
    this.shadowRoot = null;
  }
  attachShadow() {
    this.shadowRoot = new FakeElement("shadow");
    this.shadowRoot.host = this;
    return this.shadowRoot;
  }
  append(...nodes) {
    nodes.forEach((node) => this.children.push(node));
  }
  addEventListener(type, fn) {
    (this._listeners[type] = this._listeners[type] || []).push(fn);
  }
  querySelector() {
    return null;
  }
  setAttribute(name, value) {
    this.attributes[name] = String(value);
  }
  dispatchEvent() {
    return true;
  }
  set innerHTML(value) {
    this._html = String(value);
  }
  get innerHTML() {
    return this._html;
  }
  closest() {
    return this;
  }
}

const registry = new Map();
const context = {
  console,
  CustomEvent: class {
    constructor(type, init) {
      this.type = type;
      this.detail = init && init.detail;
    }
  },
  HTMLElement: FakeElement,
  customElements: {
    get(name) {
      return registry.get(name);
    },
    define(name, ctor) {
      registry.set(name, ctor);
    },
  },
  document: {
    createElement(tag) {
      return new FakeElement(tag);
    },
  },
};
context.globalThis = context;
context.window = context;
vm.createContext(context);
const source = fs.readFileSync(
  path.join(__dirname, "../custom_components/freebox_homexa/frontend/freebox-homexa-panel.js"),
  "utf8"
);
vm.runInContext(source, context);

const Panel = registry.get("freebox-homexa-panel");
assert.ok(Panel, "le composant freebox-homexa-panel doit être défini");
assert.match(source, /adapted from XAV59213\/chauffage/);

function hassFixture(language) {
  const entry = "entry-demo";
  const states = {
    "sensor.freebox_download": {
      state: "842.4",
      attributes: { friendly_name: "Download", unit_of_measurement: "kB/s" },
      last_updated: "2026-12-21T09:00:00Z",
    },
    "sensor.freebox_upload": {
      state: "112.0",
      attributes: { friendly_name: "Upload", unit_of_measurement: "kB/s" },
      last_updated: "2026-12-21T09:00:00Z",
    },
    "sensor.freebox_ipv4": { state: "203.0.113.10", attributes: { friendly_name: "IP externe" } },
    "sensor.freebox_uptime": { state: "93784", attributes: { friendly_name: "Uptime", unit_of_measurement: "s" } },
    "sensor.freebox_cpu_t": {
      state: "48",
      attributes: { friendly_name: "CPU", unit_of_measurement: "°C", device_class: "temperature" },
    },
    "sensor.missed": { state: "2", attributes: { friendly_name: "Appels manqués" } },
    "sensor.calls": {
      state: "1",
      attributes: { friendly_name: "Derniers appels", icon: "mdi:phone-log" },
      last_updated: "2026-12-21T09:00:00Z",
    },
    "sensor.voicemail": {
      state: "1",
      attributes: {
        friendly_name: "Messagerie",
        voicemail: true,
        messages: [{ date: "2026-12-21T08:12:00Z", duration: 12, read: false }],
      },
    },
    "switch.freebox_wifi": { state: "on", attributes: { friendly_name: "Wi-Fi" } },
    "binary_sensor.wifi_box": {
      state: "on",
      attributes: { friendly_name: "Wi-Fi box", clients: 4, bss: [{ ssid: "Maison", band: "5 GHz" }] },
    },
    "device_tracker.phone": { state: "home", attributes: { friendly_name: "Téléphone salon" } },
    "device_tracker.laptop": { state: "not_home", attributes: { friendly_name: "Portable" } },
    "media_player.player": {
      state: "playing",
      attributes: { friendly_name: "Freebox Player", source: "TF1" },
    },
    "alarm_control_panel.home": { state: "disarmed", attributes: { friendly_name: "Alarme" } },
    "cover.shutter": { state: "closed", attributes: { friendly_name: "Volet salon" } },
    "binary_sensor.repeater": { state: "on", attributes: { friendly_name: "Répéteur salon" } },
    "button.reboot": { state: "unknown", attributes: { friendly_name: "Redémarrer" } },
    "sensor.pvr": {
      state: "1",
      attributes: {
        friendly_name: "Enregistrements",
        homexa_pvr: "scheduled",
        records: [{ name: "Journal", channel_name: "France 2", state: "waiting_start_time" }],
      },
    },
  };
  const entities = {};
  const keys = {
    "sensor.freebox_download": "rate_down",
    "sensor.freebox_upload": "rate_up",
    "sensor.freebox_ipv4": "ipv4",
    "sensor.freebox_uptime": "uptime",
    "sensor.missed": "missed",
    "sensor.calls": "calls_log",
    "sensor.voicemail": "voicemail_unread",
    "switch.freebox_wifi": "wifi",
    "binary_sensor.wifi_box": "wifi_box",
    "binary_sensor.repeater": "repeater_online",
    "button.reboot": "reboot",
  };
  Object.keys(states).forEach((id) => {
    entities[id] = { platform: "freebox_homexa", config_entry_id: entry, translation_key: keys[id] || "" };
  });
  entities["sensor.other"] = { platform: "demo", config_entry_id: "other" };
  states["sensor.other"] = { state: "1", attributes: { friendly_name: "Autre" } };
  return {
    language,
    states,
    entities,
    callWS: async (msg) => {
      if (msg.type === "history/history_during_period") {
        const id = msg.entity_ids[0];
        return { [id]: [{ s: "10" }, { s: "20" }, { s: "15" }] };
      }
      if (msg.type === "freebox_homexa/calls") {
        return { calls: [{ name: "Contact", type: "missed", new: true, number: "" }] };
      }
      return {};
    },
    callService: () => {},
  };
}

const hass = hassFixture("fr");
const data = Panel.discoverPanelData(hass, "entry-demo");
assert.equal(data.rateDown, "sensor.freebox_download");
assert.equal(data.devices.length, 2);
assert.equal(data.onlineCount, 1);
assert.equal(data.players.length, 1);
assert.equal(data.pvr.length, 1);
assert.equal(data.repeaters.length, 1);
assert.ok(!data.ids.includes("sensor.other"));

const html = Panel.renderPanelHtml(hass, data, {
  title: "Freebox Homexa",
  historyDown: [10, 20, 15],
  historyUp: [4, 8, 6],
  calls: [{ name: "Contact", type: "missed", new: true }],
});
assert.match(html, /Freebox Homexa/);
assert.match(html, /Téléchargement/);
assert.match(html, /Téléphone salon/);
assert.match(html, /Journal/);
assert.match(html, /Redémarrer la Freebox/);
assert.match(html, /polyline/);
assert.doesNotMatch(html, /06 12 34 56 78/);

const english = Panel.renderPanelHtml(hassFixture("en"), data, { title: "Freebox Homexa" });
assert.match(english, /Download/);
const fallback = Panel.renderPanelHtml(hassFixture("es"), data, { title: "Freebox Homexa" });
assert.match(fallback, /Download/);
assert.equal(Panel.langOf({ language: "de-DE" }), "de");
assert.equal(Panel.t({ language: "nl" }, "wifi"), "Wi-Fi");

const multi = hassFixture("fr");
multi.entities["sensor.freebox_download"].config_entry_id = "entry-demo";
multi.entities["sensor.second"] = { platform: "freebox_homexa", config_entry_id: "entry-two", translation_key: "rate_down" };
multi.states["sensor.second"] = { state: "1", attributes: { friendly_name: "Download 2" } };
const multiData = Panel.discoverPanelData(multi, "entry-demo");
assert.equal(multiData.entries.length, 2);
const multiHtml = Panel.renderPanelHtml(multi, multiData, { title: "Freebox Homexa", entryId: "entry-demo" });
assert.match(multiHtml, /Freebox 1/);
assert.match(multiHtml, /Freebox 2/);

const filtered = Panel.renderPanelHtml(hass, data, { title: "Freebox Homexa", filter: "offline", query: "port" });
assert.match(filtered, /Port/);
assert.doesNotMatch(filtered, /Téléphone salon/);

assert.match(source, /--primary-background-color/);
assert.match(source, /--card-background-color/);
assert.match(source, /max-width: 720px/);
assert.match(source, /history\/history_during_period/);
assert.match(source, /freebox_homexa\/calls/);

console.log("panel.cjs ok");

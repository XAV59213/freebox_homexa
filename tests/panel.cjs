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
  append(...nodes) { nodes.forEach((node) => this.children.push(node)); }
  addEventListener(type, fn) { (this._listeners[type] = this._listeners[type] || []).push(fn); }
  querySelector() { return null; }
  setAttribute(name, value) { this.attributes[name] = String(value); }
  dispatchEvent() { return true; }
  set innerHTML(value) { this._html = String(value); }
  get innerHTML() { return this._html; }
  closest() { return this; }
}

const registry = new Map();
const context = {
  console,
  CustomEvent: class { constructor(type, init) { this.type = type; this.detail = init && init.detail; } },
  HTMLElement: FakeElement,
  customElements: {
    get(name) { return registry.get(name); },
    define(name, ctor) { registry.set(name, ctor); },
  },
  document: { createElement(tag) { return new FakeElement(tag); } },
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
assert.match(source, /ha-icon/);

function hassFixture(language) {
  const entry = "entry-demo";
  const states = {
    "sensor.freebox_download": { state: "842.4", attributes: { friendly_name: "Download", unit_of_measurement: "kB/s" }, last_updated: "2026-12-21T09:00:00Z" },
    "sensor.freebox_upload": { state: "112.0", attributes: { friendly_name: "Upload", unit_of_measurement: "kB/s" }, last_updated: "2026-12-21T09:00:00Z" },
    "sensor.freebox_ipv4": { state: "203.0.113.10", attributes: { friendly_name: "IP externe" } },
    "sensor.freebox_uptime": { state: "93784", attributes: { friendly_name: "Uptime", unit_of_measurement: "s" } },
    "sensor.freebox_cpu_t": { state: "48", attributes: { friendly_name: "CPU", unit_of_measurement: "°C", device_class: "temperature" } },
    "sensor.missed": { state: "2", attributes: { friendly_name: "Freebox v7 Appels manqués" } },
    "sensor.calls": { state: "1", attributes: { friendly_name: "Derniers appels", icon: "mdi:phone-log" }, last_updated: "2026-12-21T09:00:00Z" },
    "sensor.voicemail": { state: "1", attributes: { friendly_name: "Messagerie", voicemail: true, messages: [{ id: "msg-demo", date: "2026-12-21T08:12:00Z", duration: 12, read: false }] } },
    "switch.freebox_wifi": { state: "on", attributes: { friendly_name: "Wi-Fi" } },
    "binary_sensor.wifi_box": { state: "on", attributes: { friendly_name: "Wi-Fi box", clients: 4, bss: [{ ssid: "Maison", band: "5 GHz" }] } },
    "device_tracker.phone": { state: "home", attributes: { friendly_name: "Téléphone salon", connectivity: "wifi", wifi_band_label: "5 GHz" } },
    "device_tracker.camera": { state: "home", attributes: { friendly_name: "IPCamera jardin" } },
    "device_tracker.laptop": { state: "not_home", attributes: { friendly_name: "Portable" } },
    "device_tracker.laptop2": { state: "not_home", attributes: { friendly_name: "Portable" } },
    "media_player.player": { state: "on", attributes: { friendly_name: "Freebox Player", source: "TF1", media_title: "Journal", volume_level: 0.35, is_volume_muted: false, player_id: 1, supported_features: 152461 } },
    "alarm_control_panel.home": { state: "disarmed", attributes: { friendly_name: "Alarme" } },
    "cover.shutter": { state: "closed", attributes: { friendly_name: "Volet salon" } },
    "binary_sensor.door": { state: "on", attributes: { friendly_name: "Porte entrée" } },
    "camera.salon": { state: "idle", attributes: { friendly_name: "Caméra Salon" } },
    "camera.salon2": { state: "unavailable", attributes: { friendly_name: "Caméra salon" } },
    "binary_sensor.repeater": { state: "on", attributes: { friendly_name: "Répéteur salon En ligne", clients: 3 } },
    "button.reboot": { state: "unknown", attributes: { friendly_name: "Redémarrer" } },
    "binary_sensor.dect_hook": { state: "off", attributes: { friendly_name: "Combiné 1", handset_id: "1" } },
    "binary_sensor.dect_ring": { state: "off", attributes: { friendly_name: "Combiné 1 sonne", handset_id: "1" } },
    "button.dect_on": { state: "unknown", attributes: { friendly_name: "Sonner DECT" } },
    "button.dect_off": { state: "unknown", attributes: { friendly_name: "Arrêter DECT" } },
    "button.fxs_on": { state: "unknown", attributes: { friendly_name: "Sonner FXS" } },
    "button.fxs_off": { state: "unknown", attributes: { friendly_name: "Arrêter FXS" } },
    "sensor.pvr": { state: "1", attributes: { friendly_name: "Enregistrements", homexa_pvr: "scheduled", records: [{ name: "Journal", channel_name: "France 2" }] } },
  };
  const entities = {};
  const keys = {
    "sensor.freebox_download": "rate_down", "sensor.freebox_upload": "rate_up", "sensor.freebox_ipv4": "ipv4",
    "sensor.freebox_uptime": "uptime", "sensor.missed": "missed", "sensor.calls": "calls_log",
    "sensor.voicemail": "voicemail_unread", "switch.freebox_wifi": "wifi", "binary_sensor.wifi_box": "wifi_box",
    "binary_sensor.repeater": "repeater_online", "binary_sensor.door": "dws", "button.reboot": "reboot",
    "binary_sensor.dect_hook": "dect_off_hook", "binary_sensor.dect_ring": "dect_ringing",
    "button.dect_on": "start_dect_ring", "button.dect_off": "stop_dect_ring",
    "button.fxs_on": "start_fxs_ring", "button.fxs_off": "stop_fxs_ring",
  };
  Object.keys(states).forEach((id) => {
    entities[id] = { platform: "freebox_homexa", config_entry_id: entry, translation_key: keys[id] || "" };
  });
  entities["sensor.other"] = { platform: "demo", config_entry_id: "other" };
  states["sensor.other"] = { state: "1", attributes: { friendly_name: "Autre" } };
  return { language, states, entities, callWS: async () => ({}), callService: () => {} };
}

const hass = hassFixture("fr");
const data = Panel.discoverPanelData(hass, "entry-demo");
assert.equal(data.rateDown, "sensor.freebox_download");
assert.equal(data.devices.length, 3);
assert.equal(data.onlineCount, 2);
assert.equal(data.cameras.length, 1);
assert.equal(data.players.length, 1);
assert.equal(data.pvr.length, 1);
assert.equal(data.repeaters.length, 1);
assert.ok(!data.ids.includes("sensor.other"));
assert.equal(Panel.formatPhone("+33612345678"), "06 12 34 56 78");

const overview = Panel.renderPanelHtml(hass, data, {
  title: "Freebox Homexa", page: "overview", historyDown: [10, 20, 15], historyUp: [4, 8, 6],
});
assert.match(overview, /Freebox Homexa/);
assert.match(overview, /Téléchargement/);
assert.match(overview, /Redémarrer/);
assert.match(overview, /Wi-Fi activé/);
assert.match(overview, /842,4 ko\/s/);
assert.match(overview, /Messagerie non lue/);
assert.match(overview, /mdi:shield-home/);
assert.match(overview, /Descendant/);
assert.match(overview, /ha-icon/);
assert.match(overview, /Vue d(&#39;|')ensemble/);
assert.match(overview, /1 ouvert/);
assert.doesNotMatch(overview, /1 ouverts/);
assert.doesNotMatch(overview, /kB\/s/);

const devices = Panel.renderPanelHtml(hass, data, { title: "Freebox Homexa", page: "devices" });
assert.match(devices, /Téléphone salon/);
assert.match(devices, /mdi:cellphone/);
assert.match(devices, /mdi:cctv/);
assert.match(devices, /data-sort="seen"/);
assert.match(devices, /data-link="wifi5"/);
assert.doesNotMatch(devices, /Portable/);
const offline = Panel.renderPanelHtml(hass, data, { title: "Freebox Homexa", page: "devices", showOffline: true, query: "port" });
assert.match(offline, /Portable/);
assert.doesNotMatch(offline, /Téléphone salon/);

const phone = Panel.renderPanelHtml(hass, data, {
  title: "Freebox Homexa", page: "phone",
  calls: [{ name: "Atelier", type: "missed", new: true, number: "0612345678", datetime: "2026-12-21T08:10:00Z", duration: 42 }],
});
assert.match(phone, /Manqué/);
assert.doesNotMatch(phone, /data-phone-host/);
assert.match(phone, /Sur le Player/);
assert.match(phone, /Sur mon téléphone/);
assert.match(phone, /Supprimer/);
assert.match(phone, /Combiné 1 · Raccroché/);
assert.match(phone, /Sonner FXS/);
assert.doesNotMatch(phone, /Décroché \?/);
assert.doesNotMatch(phone, /Ajoutez un lecteur/);
assert.match(phone, /Atelier/);
assert.match(phone, /06 12 34 56 78/);
assert.doesNotMatch(phone, /\+33/);
assert.doesNotMatch(phone, /Freebox v7 Appels manqués/);

const home = Panel.renderPanelHtml(hass, data, { title: "Freebox Homexa", page: "home" });
assert.match(home, /Volet salon/);
assert.match(home, /state-chip/);
assert.match(home, /Ouvert/);
assert.doesNotMatch(home, /Ouvrir/);
assert.match(home, /tile-name/);
assert.match(home, /Caméra Salon/);
assert.equal((home.match(/Caméra [Ss]alon/g) || []).length, 1);

const network = Panel.renderPanelHtml(hass, data, { title: "Freebox Homexa", page: "network" });
assert.match(network, /data-server-host/);
assert.doesNotMatch(network, /Freebox Server/);
assert.match(network, /Répéteur salon/);
assert.doesNotMatch(network, /Répéteur salon En ligne/);

const tv = Panel.renderPanelHtml(hass, data, { title: "Freebox Homexa", page: "tv" });
assert.match(tv, /data-tnt-host/);
assert.match(tv, /embed-card/);
assert.match(tv, /Freebox Player/);
assert.match(tv, /35 %/);
assert.match(tv, /\/freebox_homexa\/youtube\.png/);
assert.match(tv, /\/freebox_homexa\/netflix\.png/);
assert.match(tv, /Disney\+/);
assert.match(tv, /Prime Video/);
assert.match(tv, /Navigateur/);
assert.match(tv, /Canal\+/);
assert.match(tv, />Max</);
assert.match(tv, /Apple TV/);
assert.match(tv, /data-app-url="https:\/\/www\.disneyplus\.com"/);
assert.match(tv, /data-app-url="https:\/\/www\.canalplus\.com"/);
assert.match(tv, /data-app-url="https:\/\/play\.max\.com"/);
assert.match(tv, /data-app-url="https:\/\/tv\.apple\.com"/);
assert.match(tv, /data-app-url="https:\/\/www\.primevideo\.com"/);
assert.match(tv, /data-app-url="https:\/\/www\.google\.com"/);
assert.doesNotMatch(tv, />YT</);
assert.doesNotMatch(tv, /Spotify|Deezer|Molotov|OQEE|France\.tv|Arte/);
assert.match(source, /PLAYER_APP_BUTTONS/);
assert.match(source, /play\.max\.com/);
assert.match(tv, /data-remote="ok"/);
assert.match(tv, /data-remote="power"/);
assert.match(tv, /data-remote="vol_dec"/);
assert.match(tv, /data-remote="vol_inc"/);
assert.match(tv, /data-remote="mute"/);
assert.match(tv, /Volume \+/);
assert.match(tv, /Volume -/);
assert.match(tv, /data-volume="media_player\.player"/);
assert.doesNotMatch(tv, /data-volume-step/);
const pvrSource = fs.readFileSync(
  path.join(__dirname, "../custom_components/freebox_homexa/frontend/homexa-pvr-card.js"),
  "utf8"
);
assert.match(pvrSource, /Aucun enregistrement trouvé sur le disque de la Freebox\./);
assert.match(pvrSource, /permission_missing/);
assert.match(pvrSource, /Gestion des accès, Applications, sélectionnez Freebox Homexa/);
assert.doesNotMatch(pvrSource, /espace Free TV/);
assert.match(pvrSource, /state\.attributes\.recordings/);
assert.match(source, /remote_key_\$\{code\}/);
assert.match(source, /_sendRemote\(btn\.dataset\.player, btn\.dataset\.remote\)/);
assert.match(tv, /mdi:power/);
assert.match(tv, /class="player-power on"/);
assert.match(tv, /data-power="media_player\.player"/);
assert.match(tv, /Accueil/);
assert.doesNotMatch(tv, /mdi:remote"><\/ha-icon><\/button><button/);
assert.match(source, /homexa-tnt-card/);
assert.match(source, /removeChild/);
const tntSource = fs.readFileSync(
  path.join(__dirname, "../custom_components/freebox_homexa/frontend/homexa-tnt-card.js"),
  "utf8"
);
assert.match(tntSource, /slotKey === "current"/);
assert.match(tntSource, /_tvHaEnabled && slotKey === "current"/);
assert.doesNotMatch(tntSource, /slotKey === "next"[\s\S]{0,80}_buildWatchActions/);
assert.match(tv, /Journal/);
assert.match(tv, /TF1/);
assert.match(tv, /player-art-ph/);
assert.doesNotMatch(tv, /player-artwork/);

function tvWithPlayer(state, attributes, extra) {
  const next = hassFixture("fr");
  next.states["media_player.player"] = { state, attributes: Object.assign({ friendly_name: "Freebox Player", volume_level: 0.51, is_volume_muted: false, supported_features: 152461 }, attributes) };
  if (extra) Object.assign(next, extra);
  return Panel.renderPanelHtml(next, Panel.discoverPanelData(next, "entry-demo"), { title: "Freebox Homexa", page: "tv", narrow: true });
}
const proxy = "/api/media_player_proxy/media_player.player?token=demo&cache=1";
const withArt = tvWithPlayer("playing", { entity_picture: proxy, media_title: "Journal", media_channel: "TF1", source: "TV" });
assert.match(withArt, /class="player-artwork"/);
assert.match(withArt, /src="\/api\/media_player_proxy\/media_player\.player\?token=demo&amp;cache=1"/);
assert.match(withArt, /Journal/);
assert.match(withArt, /TF1/);
assert.match(withArt, /player-art-ph" hidden/);
const viaHassUrl = tvWithPlayer("playing", { entity_picture: proxy, media_title: "Journal", media_channel: "TF1" }, {
  hassUrl: (path) => "https://ha.example" + path,
});
assert.match(viaHassUrl, /src="https:\/\/ha\.example\/api\/media_player_proxy\/media_player\.player\?token=demo&amp;cache=1"/);
assert.match(viaHassUrl, /src="https:\/\/ha\.example\/freebox_homexa\/youtube\.png"/);
const appLogo = tvWithPlayer("on", { media_image_url: "/freebox_homexa/youtube.png", media_title: "YouTube", source: "YouTube" });
assert.match(appLogo, /src="\/freebox_homexa\/youtube\.png"/);
const nextProg = tvWithPlayer("playing", { entity_picture: "/api/media_player_proxy/media_player.player?token=demo&cache=2", media_title: "Météo", media_channel: "France 2", source: "TV" });
assert.match(nextProg, /cache=2/);
assert.match(nextProg, /Météo/);
assert.match(nextProg, /France 2/);
assert.doesNotMatch(nextProg, /Journal/);
const offPlayer = tvWithPlayer("off", { entity_picture: proxy, media_title: "Journal", media_channel: "TF1" });
assert.doesNotMatch(offPlayer, /player-artwork/);
assert.match(offPlayer, /Aucune diffusion/);
assert.equal((offPlayer.match(/Aucune diffusion/g) || []).length, 1);
assert.doesNotMatch(offPlayer, /player-meta/);
assert.doesNotMatch(offPlayer, /Journal/);
assert.match(withArt, /player-meta/);
assert.doesNotMatch(tvWithPlayer("playing", { entity_picture: "javascript:alert(1)", media_title: "Journal" }), /player-artwork/);
assert.match(tvWithPlayer("playing", { entity_picture: '/a" onerror="bad', media_title: "Journal" }), /&quot;/);
const powerOff = tvWithPlayer("off", { supported_features: 152461 });
assert.match(powerOff, /class="player-power off"/);
assert.match(powerOff, /title="Allumer"/);
const powerMissing = tvWithPlayer("playing", { supported_features: 152077 });
assert.match(powerMissing, /class="player-power on"/);
assert.doesNotMatch(powerMissing, /disabled/);
const powerUnavailable = tvWithPlayer("unavailable", { supported_features: 152461 });
assert.match(powerUnavailable, /player-power off" data-power="media_player\.player"[^>]*disabled/);
assert.match(powerUnavailable, /Commande d(?:'|&#39;)alimentation indisponible/);
assert.match(source, /media_player", off \? "turn_on" : "turn_off"/);
assert.match(source, /_sendRemote\(playerId, "power"\)/);
assert.match(source, /_bindArtwork/);
assert.match(source, /\.narrow \.player-now/);

const english = Panel.renderPanelHtml(hassFixture("en"), data, { title: "Freebox Homexa", page: "overview" });
assert.match(english, /Download/);
const fallback = Panel.renderPanelHtml(hassFixture("es"), data, { title: "Freebox Homexa", page: "overview" });
assert.match(fallback, /Download/);
assert.equal(Panel.langOf({ language: "de-DE" }), "de");
assert.equal(Panel.t({ language: "nl" }, "wifi"), "Wi-Fi");

const multi = hassFixture("fr");
multi.entities["sensor.second"] = { platform: "freebox_homexa", config_entry_id: "entry-two", translation_key: "rate_down" };
multi.states["sensor.second"] = { state: "1", attributes: { friendly_name: "Download 2" } };
const multiData = Panel.discoverPanelData(multi, "entry-demo");
assert.equal(multiData.entries.length, 2);
const multiHtml = Panel.renderPanelHtml(multi, multiData, { title: "Freebox Homexa", entryId: "entry-demo", page: "overview" });
assert.match(multiHtml, /Freebox 1/);
assert.match(multiHtml, /Freebox 2/);

assert.match(source, /--paper-font-body1_-_font-family, var\(--ha-font-family-body, Roboto, system-ui, sans-serif\)/);
assert.match(source, /--primary-background-color/);
assert.match(source, /--card-background-color/);
assert.match(source, /safe-area-inset/);
assert.match(source, /\.narrow \.nav \{[^}]*overflow:hidden/);
assert.doesNotMatch(source, /\.narrow \.nav \{[^}]*overflow:auto/);
assert.match(source, /history\/history_during_period/);
assert.match(source, /freebox_homexa\/calls/);

assert.equal(Panel.detectBoxFamily("Freebox v7 (r1) fbxgw7-r1/full fbxgw7r"), "delta");
assert.equal(Panel.detectBoxFamily("Freebox Server (v6) fbxgw-r1/full"), "revolution");
assert.equal(Panel.detectBoxFamily("Freebox Mini 4K fbxgw-r1/mini"), "mini");
assert.equal(Panel.detectBoxFamily("Freebox One fbxgw-r2/one"), "one");
assert.equal(Panel.detectBoxFamily("Freebox v8 (r1) fbxgw8-r1 fbxgw8r"), "pop");
assert.equal(Panel.detectBoxFamily("Freebox Pop S"), "pop_s");
assert.equal(Panel.detectBoxFamily("Freebox v9 (r1) fbxgw9-r1"), "ultra");
assert.equal(Panel.detectBoxFamily("Freebox Ultra Essentiel"), "ultra_essentiel");
assert.equal(Panel.detectBoxFamily("fbxgw-r1"), "generic");
assert.equal(Panel.detectBoxFamily("Test"), "generic");

function boxFixture(model, extra) {
  const hassBox = hassFixture("fr");
  hassBox.devices = { srv: { model, model_id: extra && extra.modelId, hw_version: extra && extra.board, name: "Freebox Server" } };
  Object.keys(hassBox.entities).forEach((id) => { hassBox.entities[id].device_id = "srv"; });
  if (extra && extra.fan) {
    hassBox.states["sensor.fan"] = { state: String(extra.fan), attributes: { friendly_name: "Ventilateur 1", unit_of_measurement: "rpm" } };
    hassBox.entities["sensor.fan"] = { platform: "freebox_homexa", config_entry_id: "entry-demo", translation_key: "fan_rpm", device_id: "srv" };
  }
  if (extra && extra.ports) {
    extra.ports.forEach((up, index) => {
      const id = `binary_sensor.port_${index + 1}`;
      hassBox.states[id] = { state: up ? "on" : "off", attributes: { friendly_name: `Lien Ethernet ${index + 1}` } };
      hassBox.entities[id] = { platform: "freebox_homexa", config_entry_id: "entry-demo", translation_key: "port_link", device_id: "srv" };
    });
  }
  if (extra && extra.media) {
    hassBox.states["device_tracker.server"] = { state: "home", attributes: { friendly_name: "Freebox Server", connection_type: extra.media } };
    hassBox.entities["device_tracker.server"] = { platform: "freebox_homexa", config_entry_id: "entry-demo", translation_key: "device_router", device_id: "srv" };
  }
  return hassBox;
}

const deltaHass = boxFixture("Freebox v7 (r1)", { modelId: "fbxgw7-r1/full", board: "fbxgw7r", fan: 1739, ports: [true, true, false, false], media: "ftth" });
const deltaData = Panel.discoverPanelData(deltaHass, "entry-demo");
assert.equal(deltaData.family, "delta");
const deltaPage = Panel.renderPanelHtml(deltaHass, deltaData, {
  title: "Freebox Homexa", page: "box", narrow: true,
  tempHistory: { "sensor.freebox_cpu_t": [44, 46, 48, 47] },
});
assert.match(deltaPage, /Ma Freebox/);
const deltaDesktop = Panel.renderPanelHtml(deltaHass, deltaData, { title: "Freebox Homexa", page: "box" });
assert.match(deltaDesktop, /Ma Freebox/);
assert.match(deltaDesktop, /mdi:menu|mdi:router-wireless/);
assert.match(deltaDesktop, /ha-icon/);
assert.match(deltaPage, /Freebox Delta/);
assert.match(deltaPage, /Freebox Server v7 · Player Devialet/);
assert.doesNotMatch(deltaPage, /Server Freebox v7\./);
assert.match(deltaPage, /Ma box/);
assert.match(deltaPage, /leader|stroke="rgba\(226,232,240/);
assert.ok(deltaPage.indexOf('data-page="overview"') < deltaPage.indexOf('data-page="box"'));
assert.match(deltaPage, /1[\s\u00a0\u202f]?739 rpm/);
assert.match(deltaPage, /48 °C/);
assert.match(deltaPage, /2\/4 connectés/);
assert.match(deltaPage, /Fibre/);
assert.match(deltaPage, /Ventilateur/);
assert.match(deltaPage, /Températures/);
assert.match(deltaPage, /temp-spark/);
assert.match(deltaPage, /Normal/);
assert.match(deltaPage, /data-page="box"/);
assert.equal((deltaPage.match(/data-page="/g) || []).length, 8);
assert.match(deltaPage, /\/freebox_homexa\/img\/delta_server\.webp/);
assert.match(deltaPage, /loading="lazy"/);
assert.match(deltaPage, /data-hero="player"/);
assert.match(deltaPage, /Player Devialet/);
assert.doesNotMatch(deltaPage, /class="box-svg"/);
const playerPage = Panel.renderPanelHtml(deltaHass, deltaData, { title: "Freebox Homexa", page: "box", heroView: "player" });
assert.match(playerPage, /\/freebox_homexa\/img\/delta_player\.webp/);
assert.match(playerPage, /35 %/);
assert.doesNotMatch(playerPage, /1739 rpm|1[\s\u00a0\u202f]?739 rpm/);
assert.doesNotMatch(deltaPage, /Anomalie/);

const sparse = boxFixture("Freebox v7 (r1)", { modelId: "fbxgw7-r1" });
const sparseData = Panel.discoverPanelData(sparse, "entry-demo");
const sparsePage = Panel.renderPanelHtml(sparse, sparseData, { title: "Freebox Homexa", page: "box" });
assert.doesNotMatch(sparsePage, /rpm/);
assert.doesNotMatch(sparsePage, /connectés/);
assert.doesNotMatch(sparsePage, /Fibre/);
assert.match(sparsePage, /48 °C/);

const unknown = boxFixture("Test");
const unknownPage = Panel.renderPanelHtml(unknown, Panel.discoverPanelData(unknown, "entry-demo"), { title: "Freebox Homexa", page: "box" });
assert.match(unknownPage, /Freebox Server/);
assert.doesNotMatch(unknownPage, /Freebox Delta/);

const popS = Panel.renderPanelHtml(boxFixture("Freebox Pop S"), Panel.discoverPanelData(boxFixture("Freebox Pop S"), "entry-demo"), { title: "Freebox Homexa", page: "box" });
assert.match(popS, /Freebox Pop S/);
assert.match(popS, /\/freebox_homexa\/img\/pop_s\.webp/);
assert.match(source, /Illustration Pop S d'après l'idée d'Alexandre Feraud/);
const ultra = Panel.renderPanelHtml(boxFixture("Freebox v9 (r1)"), Panel.discoverPanelData(boxFixture("Freebox v9 (r1)"), "entry-demo"), { title: "Freebox Homexa", page: "box" });
assert.match(ultra, /Freebox Ultra/);
const revolution = Panel.renderPanelHtml(boxFixture("Freebox Révolution"), Panel.discoverPanelData(boxFixture("Freebox Révolution"), "entry-demo"), { title: "Freebox Homexa", page: "box" });
assert.match(revolution, /Freebox Révolution/);
assert.match(revolution, /class="box-svg"/);
["delta_server.webp", "delta_player.webp", "pop_s.webp"].forEach((name) => {
  assert.ok(fs.existsSync(path.join(__dirname, "../custom_components/freebox_homexa/frontend/img", name)), name);
});

assert.match(source, /loadHistory\(this\._hass, id, 24\)/);
assert.match(source, /\.narrow \.status-row/);
assert.match(source, /captureViewState/);
assert.match(source, /restoreViewState/);
assert.match(source, /_lastPanelHtml/);
assert.match(source, /_restorePageScroll/);

{
  const pvrRegistry = new Map();
  class PvrElement {
    constructor() { this.shadowRoot = null; this._html = ""; }
    attachShadow() {
      const root = {
        childElementCount: 0,
        innerHTML: "",
        querySelectorAll() { return []; },
      };
      this.shadowRoot = root;
      return root;
    }
  }
  const pvrContext = {
    console,
    HTMLElement: PvrElement,
    customElements: {
      get(name) { return pvrRegistry.get(name); },
      define(name, ctor) { pvrRegistry.set(name, ctor); },
    },
    document: { createElement() { return new PvrElement(); } },
    window: {},
  };
  pvrContext.window = pvrContext;
  pvrContext.globalThis = pvrContext;
  vm.createContext(pvrContext);
  vm.runInContext(pvrSource, pvrContext);
  const PvrCard = pvrRegistry.get("homexa-pvr-card");
  const finishedCard = new PvrCard();
  finishedCard.setConfig({ integre: true });
  finishedCard.hass = {
    language: "fr",
    states: {
      "sensor.enregistrements_programmes": {
        attributes: {
          homexa_pvr: "scheduled",
          records: [],
          repeats: [],
          recordings: [{ id: 22, name: "Dessin animé", channel_name: "Gulli", state: "finished", start: "2025-03-12T18:00:00+01:00", end: "2025-03-12T18:30:00+01:00" }],
        },
      },
    },
  };
  assert.match(finishedCard.shadowRoot.innerHTML, /Dessin animé/);
  assert.match(finishedCard.shadowRoot.innerHTML, /Gulli/);
  const emptyCard = new PvrCard();
  emptyCard.setConfig({ integre: true });
  emptyCard.hass = {
    language: "fr",
    states: { "sensor.enregistrements_programmes": { attributes: { homexa_pvr: "scheduled", records: [], repeats: [], recordings: [] } } },
  };
  assert.match(emptyCard.shadowRoot.innerHTML, /Aucun enregistrement trouvé sur le disque de la Freebox/);
  const denied = new PvrCard();
  denied.setConfig({ integre: true });
  denied.hass = {
    language: "fr",
    states: { "sensor.enregistrements_programmes": { attributes: { homexa_pvr: "scheduled", permission_missing: true } } },
  };
  assert.match(denied.shadowRoot.innerHTML, /Freebox Homexa/);
  assert.match(denied.shadowRoot.innerHTML, /Enregistrements TV/);
}

const { spawnSync } = require("node:child_process");
const http = require("node:http");
const chrome = ["/usr/bin/google-chrome-stable", "/usr/bin/google-chrome", "/usr/bin/chromium"].find((bin) => fs.existsSync(bin));
assert.ok(chrome, "Chrome is required to verify carousel scroll across hass updates");

const frontend = path.join(__dirname, "../custom_components/freebox_homexa/frontend");
const page = `<!DOCTYPE html><html><body>
<script>
  customElements.define("ha-card", class extends HTMLElement {});
  customElements.define("ha-icon", class extends HTMLElement {});
</script>
<script src="/freebox_homexa/homexa-tnt-card.js"></script>
<script src="/freebox_homexa/freebox-homexa-panel.js"></script>
<script>
  const poster = "data:image/svg+xml," + encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" width="40" height="60"><rect width="40" height="60" fill="#1d4ed8"/></svg>');
  function hassAt(step) {
    const states = {
      "sensor.freebox_uptime": { state: String(1000 + step), attributes: { friendly_name: "Uptime", unit_of_measurement: "s" } },
      "media_player.player": { state: "on", attributes: { friendly_name: "Freebox Player", source: "TF1", volume_level: 0.3, supported_features: 1 } }
    };
    const entities = {
      "sensor.freebox_uptime": { platform: "freebox_homexa", config_entry_id: "entry-demo", translation_key: "uptime" },
      "media_player.player": { platform: "freebox_homexa", config_entry_id: "entry-demo" }
    };
    for (let i = 1; i <= 6; i++) {
      const id = "sensor.tnt_" + i;
      states[id] = { state: "Ch" + i, last_changed: "tick-" + step, attributes: {
        homexa_tnt: true, channel_id: "TF1.fr", channel_name: "Chaîne " + i, channel_number: i,
        current: { title: "Programme " + i, category: "Film", poster, start: "2026-12-22T12:00:00Z", stop: "2026-12-22T14:00:00Z" },
        next: { title: "Suite " + i, category: "Série", poster, start: "2026-12-22T14:00:00Z", stop: "2026-12-22T15:00:00Z" }
      }};
      entities[id] = { platform: "freebox_homexa", config_entry_id: "entry-demo" };
    }
    return { language: "fr", states, entities, callWS: async () => ({}), callService() {}, connection: { sendMessagePromise: async () => ({ enabled: true, version: "3.0.8-homexa.11", channel_order: {} }) } };
  }
  const panel = document.createElement("freebox-homexa-panel");
  document.body.appendChild(panel);
  panel._page = "tv";
  panel.hass = hassAt(0);
  requestAnimationFrame(() => {
    const card = panel._tntCard;
    const carousel = card && card.querySelector(".carousel");
    if (!carousel) { document.body.dataset.result = JSON.stringify({ error: "carousel missing" }); return; }
    carousel.scrollLeft = 180;
    window.scrollTo(0, 220);
    const before = carousel.scrollLeft;
    const pageBefore = window.scrollY;
    for (let step = 1; step <= 5; step++) panel.hass = hassAt(step);
    requestAnimationFrame(() => {
      const nextCarousel = panel._tntCard.querySelector(".carousel");
      document.body.dataset.result = JSON.stringify({
        before,
        after: nextCarousel ? nextCarousel.scrollLeft : -1,
        pageBefore,
        pageAfter: window.scrollY,
        sameCard: panel._tntCard === card,
        view: panel._tntCard._view
      });
    });
  });
</script>
</body></html>`;

const server = http.createServer((req, res) => {
  if (req.url === "/" || req.url === "/index.html") {
    res.writeHead(200, { "content-type": "text/html; charset=utf-8" });
    res.end(page);
    return;
  }
  const file = req.url === "/freebox_homexa/homexa-tnt-card.js"
    ? path.join(frontend, "homexa-tnt-card.js")
    : req.url === "/freebox_homexa/freebox-homexa-panel.js"
      ? path.join(frontend, "freebox-homexa-panel.js")
      : null;
  if (!file) { res.writeHead(404); res.end("missing"); return; }
  res.writeHead(200, { "content-type": "text/javascript; charset=utf-8" });
  res.end(fs.readFileSync(file));
});

server.listen(0, "127.0.0.1", async () => {
  const port = server.address().port;
  const spawnChrome = () => {
    const profile = fs.mkdtempSync(path.join(require("node:os").tmpdir(), "homexa-scroll-"));
    const proc = require("node:child_process").spawn(chrome, [
      "--headless=new", "--disable-gpu", "--no-sandbox", "--disable-dev-shm-usage",
      `--user-data-dir=${profile}`, "--remote-debugging-port=0", "about:blank",
    ], { stdio: "ignore" });
    return { proc, portFile: path.join(profile, "DevToolsActivePort") };
  };
  const waitForPort = async (portFile, proc) => {
    const deadline = Date.now() + 15000;
    while (!fs.existsSync(portFile) && proc.exitCode === null && Date.now() < deadline) {
      await new Promise((resolve) => setTimeout(resolve, 50));
    }
    return fs.existsSync(portFile);
  };
  let launched = spawnChrome();
  if (!(await waitForPort(launched.portFile, launched.proc))) {
    launched.proc.kill("SIGTERM");
    launched = spawnChrome();
    assert.ok(await waitForPort(launched.portFile, launched.proc), "Chrome DevTools did not start");
  }
  const chromeProc = launched.proc;
  const portFile = launched.portFile;
  const debugPort = fs.readFileSync(portFile, "utf8").split("\n")[0].trim();
  try {
    const targets = await (await fetch(`http://127.0.0.1:${debugPort}/json/list`)).json();
    const pageTarget = targets.find((target) => target.type === "page") || targets[0];
    const ws = new WebSocket(pageTarget.webSocketDebuggerUrl);
    let nextId = 0;
    const pending = new Map();
    ws.addEventListener("message", (event) => {
      const message = JSON.parse(event.data);
      if (message.id && pending.has(message.id)) pending.get(message.id)(message);
    });
    const send = (method, params) => {
      const id = ++nextId;
      ws.send(JSON.stringify({ id, method, params }));
      return new Promise((resolve) => pending.set(id, resolve));
    };
    await new Promise((resolve) => ws.addEventListener("open", resolve));
    await send("Runtime.enable");
    await send("Page.enable");
    await send("Page.navigate", { url: `http://127.0.0.1:${port}/` });
    const readyDeadline = Date.now() + 8000;
    let carouselReady = false;
    while (!carouselReady && Date.now() < readyDeadline) {
      const probe = await send("Runtime.evaluate", {
        returnByValue: true,
        expression: `(() => {
          const panel = document.querySelector("freebox-homexa-panel");
          const card = panel && panel._tntCard;
          const carousel = card && card.querySelector(".carousel");
          return !!(carousel && carousel.scrollWidth > carousel.clientWidth + 20);
        })()`,
      });
      carouselReady = !!(probe.result && probe.result.result && probe.result.result.value);
      if (!carouselReady) await new Promise((resolve) => setTimeout(resolve, 100));
    }
    await send("Runtime.evaluate", {
      expression: `(() => {
        const panel = document.querySelector("freebox-homexa-panel");
        const card = panel && panel._tntCard;
        const style = document.createElement("style");
        style.textContent = ".carousel { scroll-behavior: auto !important; }";
        (card || document.head).appendChild(style);
      })()`,
    });
    const evaluated = await send("Runtime.evaluate", {
      awaitPromise: true,
      returnByValue: true,
      expression: `(() => {
        const panel = document.querySelector("freebox-homexa-panel");
        const card = panel && panel._tntCard;
        const carousel = card && card.querySelector(".carousel");
        if (!carousel) return { error: "carousel missing" };
        carousel.scrollLeft = 240;
        window.scrollTo(0, 180);
        const overlay = card._els && card._els.playerOverlay;
        const video = card._els && card._els.playerVideo;
        if (overlay) overlay.hidden = false;
        const before = carousel.scrollLeft;
        const pageBefore = window.scrollY;
        const hass = panel._hass;
        for (let step = 1; step <= 5; step++) {
          panel.hass = Object.assign({}, hass, { states: Object.assign({}, hass.states, {
            "sensor.freebox_uptime": { state: String(4000 + step), attributes: hass.states["sensor.freebox_uptime"].attributes }
          })});
        }
        return new Promise((resolve) => setTimeout(() => {
          const next = panel._tntCard.querySelector(".carousel");
          resolve({
            before,
            after: next ? next.scrollLeft : -1,
            pageBefore,
            pageAfter: window.scrollY,
            sameCard: panel._tntCard === card,
            sameVideo: panel._tntCard._els && panel._tntCard._els.playerVideo === video,
            overlayOpen: Boolean(panel._tntCard._els && panel._tntCard._els.playerOverlay && panel._tntCard._els.playerOverlay.hidden === false),
            view: panel._tntCard._view,
            scrollWidth: carousel.scrollWidth,
            clientWidth: carousel.clientWidth
          });
        }, 250));
      })()`,
    });
    ws.close();
    const result = evaluated.result.result.value;
    assert.equal(result.error, undefined, result.error);
    assert.ok(result.before > 0, "carousel did not scroll " + JSON.stringify(result));
    assert.equal(result.after, result.before);
    assert.equal(result.sameCard, true);
    assert.equal(result.sameVideo, true);
    assert.equal(result.overlayOpen, true);
    assert.equal(result.view, "carousel");
    assert.equal(result.pageAfter, result.pageBefore);
    console.log("panel.cjs ok");
  } finally {
    chromeProc.kill("SIGTERM");
    server.close();
  }
});

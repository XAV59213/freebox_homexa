// Carrousel TNT : boutons Player / Home Assistant, sans appel réseau réel.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");

const registry = new Map();
class FakeElement {
  constructor(tag) {
    this.tagName = String(tag || "div").toUpperCase();
    this.children = [];
    this.dataset = {};
    this.style = { setProperty() {} };
    this.attributes = {};
    this._listeners = {};
    this.className = "";
    this.hidden = false;
    this.textContent = "";
    this.innerHTML = "";
  }
  appendChild(node) { this.children.push(node); return node; }
  append(...nodes) { nodes.forEach((node) => this.children.push(node)); }
  insertBefore(node) { this.children.unshift(node); return node; }
  addEventListener(type, fn) { (this._listeners[type] = this._listeners[type] || []).push(fn); }
  setAttribute(name, value) { this.attributes[name] = String(value); }
  querySelector() { return new FakeElement("div"); }
  querySelectorAll() { return []; }
  dispatchEvent() { return true; }
}
FakeElement.prototype.classList = undefined;
Object.defineProperty(FakeElement.prototype, "classList", {
  get() {
    const el = this;
    return { add(name) { el.className = (el.className ? el.className + " " : "") + name; } };
  },
});

const context = {
  console,
  CustomEvent: class { constructor(type, init) { this.type = type; this.detail = init && init.detail; } },
  HTMLElement: FakeElement,
  customElements: {
    get(name) { return registry.get(name); },
    define(name, ctor) { registry.set(name, ctor); },
  },
  document: {
    createElement(tag) { return new FakeElement(tag); },
    createTextNode(text) { const node = new FakeElement("text"); node.textContent = text; return node; },
  },
  window: {},
};
context.globalThis = context;
context.window = context;
vm.createContext(context);
vm.runInContext(
  fs.readFileSync("custom_components/freebox_homexa/frontend/homexa-tnt-card.js", "utf8"),
  context
);

const Card = registry.get("homexa-tnt-card");
assert.ok(Card, "homexa-tnt-card must be defined");
const source = fs.readFileSync("custom_components/freebox_homexa/frontend/homexa-tnt-card.js", "utf8");
assert.match(source, /Lire sur le Freebox Player/);
assert.match(source, /Lire dans Home Assistant/);
assert.match(source, /freebox_homexa\/tv_stream_start/);
assert.match(source, /tv-player-overlay/);
assert.match(source, /disconnectedCallback/);
assert.match(source, /application\/vnd.apple.mpegurl/);
assert.match(source, /_usesNativeHls/);
assert.match(source, /_tvPlaybackError/);
assert.doesNotMatch(source, /Lecture impossible\. Vérifiez le réseau local Freebox/);

const player = Object.create(Card.prototype);
assert.equal(player._tvPlaybackError({ message: "Playlist TV Freebox indisponible" }), "Playlist TV Freebox indisponible");
assert.equal(player._tvPlaybackError({ error: { message: "Chaîne introuvable" } }), "Chaîne introuvable");
assert.equal(player._usesNativeHls({ canPlayType: () => "maybe" }), true);
assert.equal(player._tvPlayerUrl("/api/hls/token/master_playlist.m3u8").indexOf("/api/hls/") !== -1, true);

const card = Object.create(Card.prototype);
card._config = { media_player: "media_player.player" };
card._hass = {
  states: {},
  callService() {},
  connection: { sendMessagePromise: async () => ({ enabled: true }) },
};
card._tvHaEnabled = true;
const actions = card._buildWatchActions("TF1", "TF1.fr");
assert.equal(actions.className, "poster-watch");
assert.equal(actions.children.length, 2);
assert.equal(actions.children[0].textContent, "Lire sur le Freebox Player");
assert.equal(actions.children[1].textContent, "Lire dans Home Assistant");

card._config = {};
const haOnly = card._buildWatchActions("TF1", "TF1.fr");
assert.equal(haOnly.children.length, 1);
assert.equal(haOnly.children[0].textContent, "Lire dans Home Assistant");

function watchLabels(tile) {
  const row = (tile.children || []).find((child) => child.className === "poster-watch");
  return row ? row.children.map((btn) => btn.textContent) : [];
}
card._config = { media_player: "media_player.player" };
card._tvHaEnabled = true;
const liveProg = { title: "Journal", start: "2026-12-22T12:00:00Z", stop: "2026-12-22T13:00:00Z" };
const liveTile = card._buildPosterCard("France 2", "current", liveProg, null, false, "France2.fr");
const nextTile = card._buildPosterCard("France 2", "next", liveProg, null, false, "France2.fr");
const primeTile = card._buildPosterCard("France 2", "prime_time", liveProg, null, false, "France2.fr");
assert.deepEqual(watchLabels(liveTile), ["Lire sur le Freebox Player", "Lire dans Home Assistant"]);
assert.deepEqual(watchLabels(nextTile), []);
assert.deepEqual(watchLabels(primeTile), []);
assert.equal(nextTile.children[0].className, "poster-card");
console.log("tnt tv playback ok");

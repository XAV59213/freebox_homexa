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
  setTimeout,
  clearTimeout,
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
assert.match(source, /Android/);
assert.match(source, /_playFmp4Hls/);
assert.match(source, /_usesNativeHls/);
assert.match(source, /\.carousel \{ display: flex; align-items: stretch;/);
assert.match(source, /\.poster-tile \{[^"]*align-self: stretch;/);
assert.match(source, /\.poster-watch \{[^"]*margin-top: auto;/);
assert.match(source, /\.poster-title \{[^"]*min-height: 2\.56em;[^"]*-webkit-line-clamp: 2;/);
assert.match(source, /\.poster-time \{[^"]*min-height: 2\.6em;[^"]*-webkit-line-clamp: 2;/);
assert.match(source, /captureViewState/);
assert.match(source, /restoreViewState/);
assert.match(source, /_tvPlaybackError/);
assert.doesNotMatch(source, /Lecture impossible\. Vérifiez le réseau local Freebox/);

const player = Object.create(Card.prototype);
assert.equal(player._tvPlaybackError({ message: "Playlist TV Freebox indisponible" }), "Playlist TV Freebox indisponible");
assert.equal(player._tvPlaybackError({ error: { message: "Chaîne introuvable" } }), "Chaîne introuvable");
context.navigator = { userAgent: "Mozilla/5.0 (iPhone; CPU iPhone OS 18_7 like Mac OS X)", platform: "iPhone", maxTouchPoints: 5 };
assert.equal(player._usesNativeHls({ canPlayType: () => "" }), true);
assert.equal(player._usesNativeHls({ canPlayType: () => "maybe" }), true);

const androidUa = "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36";
context.navigator = { userAgent: androidUa, platform: "Linux armv8l", maxTouchPoints: 5 };
assert.equal(player._usesNativeHls({ canPlayType: () => "" }), false);
assert.equal(player._usesNativeHls({ canPlayType: () => "maybe" }), false);

const haAndroidUa = "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/131.0.0.0 Mobile Safari/537.36 Home Assistant/2026.12.1";
context.navigator = { userAgent: haAndroidUa, platform: "Linux armv8l", maxTouchPoints: 5 };
assert.equal(player._usesNativeHls({ canPlayType: () => "maybe" }), false);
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

function installAndroidMse() {
  const fetches = [];
  const appended = [];
  context.URL = URL;
  context.fetch = async (url) => {
    const href = String(url);
    fetches.push(href);
    if (href.endsWith("master_playlist.m3u8")) {
      return {
        ok: true,
        text: async () => '#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=800000,CODECS="avc1.42E01E,mp4a.40.2"\nplaylist.m3u8\n',
      };
    }
    if (href.endsWith("playlist.m3u8")) {
      return {
        ok: true,
        text: async () => '#EXTM3U\n#EXT-X-MAP:URI="init.mp4"\n#EXTINF:2.0,\nsegment0.m4s\n',
      };
    }
    return { ok: true, arrayBuffer: async () => new Uint8Array([0, 1, 2, 3]).buffer };
  };
  class FakeSourceBuffer {
    constructor() { this.listeners = {}; }
    addEventListener(type, fn) { (this.listeners[type] = this.listeners[type] || []).push(fn); }
    removeEventListener(type, fn) {
      this.listeners[type] = (this.listeners[type] || []).filter((item) => item !== fn);
    }
    appendBuffer(buffer) {
      appended.push(buffer.byteLength);
      (this.listeners.updateend || []).slice().forEach((fn) => fn());
    }
  }
  class FakeMediaSource {
    addEventListener(type, fn) {
      if (type === "sourceopen") setTimeout(fn, 0);
    }
    addSourceBuffer(codecs) {
      FakeMediaSource.lastCodecs = codecs;
      return new FakeSourceBuffer();
    }
  }
  FakeMediaSource.isTypeSupported = () => true;
  context.MediaSource = FakeMediaSource;
  context.URL.createObjectURL = () => "blob:android-mse";
  return { fetches, appended, FakeMediaSource };
}

(async () => {
  const androidPlayer = Object.create(Card.prototype);
  let mseCalls = 0;
  androidPlayer._els = {
    playerVideo: {
      canPlayType: () => "maybe",
      play: async () => {},
      set src(value) { this._src = value; },
      get src() { return this._src; },
    },
  };
  androidPlayer._playFmp4Hls = async () => { mseCalls += 1; };
  context.navigator = { userAgent: androidUa, platform: "Linux armv8l", maxTouchPoints: 5 };
  await androidPlayer._attachTvPlayer("https://ha.example/api/hls/token/master_playlist.m3u8");
  assert.equal(mseCalls, 1);
  assert.equal(androidPlayer._els.playerVideo.src, undefined);

  const mse = installAndroidMse();
  const msePlayer = Object.create(Card.prototype);
  msePlayer._tvHlsAbort = false;
  msePlayer._els = {
    playerVideo: {
      canPlayType: () => "maybe",
      play: async () => {},
      set src(value) { this._src = value; },
      get src() { return this._src; },
    },
  };
  context.navigator = { userAgent: haAndroidUa, platform: "Linux armv8l", maxTouchPoints: 5 };
  const playing = msePlayer._attachTvPlayer("https://ha.example/api/hls/token/master_playlist.m3u8");
  await new Promise((resolve) => setTimeout(resolve, 30));
  msePlayer._tvHlsAbort = true;
  if (msePlayer._tvHlsTimer) clearTimeout(msePlayer._tvHlsTimer);
  await playing;
  assert.equal(msePlayer._els.playerVideo.src, "blob:android-mse");
  assert.ok(mse.fetches.some((url) => url.endsWith("master_playlist.m3u8")));
  assert.ok(mse.fetches.some((url) => url.endsWith("playlist.m3u8")));
  assert.ok(mse.fetches.some((url) => url.endsWith("init.mp4")));
  assert.ok(mse.fetches.some((url) => url.endsWith("segment0.m4s")));
  assert.ok(mse.appended.length >= 2);
  assert.match(mse.FakeMediaSource.lastCodecs, /avc1/);

  const iosPlayer = Object.create(Card.prototype);
  let iosMse = 0;
  iosPlayer._els = {
    playerVideo: {
      canPlayType: () => "",
      play: async () => {},
      set src(value) { this._src = value; },
      get src() { return this._src; },
    },
  };
  iosPlayer._playFmp4Hls = async () => { iosMse += 1; };
  context.navigator = { userAgent: "Mozilla/5.0 (iPhone; CPU iPhone OS 18_7 like Mac OS X)", platform: "iPhone", maxTouchPoints: 5 };
  await iosPlayer._attachTvPlayer("https://ha.example/api/hls/token/master_playlist.m3u8");
  assert.equal(iosMse, 0);
  assert.equal(iosPlayer._els.playerVideo.src, "https://ha.example/api/hls/token/master_playlist.m3u8");
  console.log("tnt tv playback ok");
})().catch((err) => {
  console.error(err);
  process.exit(1);
});

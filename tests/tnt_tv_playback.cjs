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
assert.match(source, /_playWebrtc/);
assert.match(source, /camera\/webrtc\/offer/);
assert.match(source, /camera\/webrtc\/get_client_config/);
assert.match(source, /Ouvrir dans VLC/);
assert.match(source, /réseau local de la Freebox/);
assert.match(source, /freebox_homexa\/tv_stream_vlc/);
assert.match(source, /vlc-x-callback/);
assert.match(source, /Ouvrir Free TV/);
assert.match(source, /https:\/\/tv\.free\.fr/);
assert.match(source, /\.tv-player-vlc-btn \{[^"]*padding: 8px 12px;[^"]*font-family: inherit;[^"]*font-size: 0\.85em;/);
assert.doesNotMatch(source, /oqee/i);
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
assert.equal(player._tvPlaybackError({ message: "Playlist HLS HTTP 404" }), "Home Assistant n'a pas pu préparer la lecture de cette chaîne.");
assert.doesNotMatch(player._tvPlaybackError({ message: "Playlist HLS HTTP 404" }), /404/);
assert.equal(player._tvPlaybackError({ error: { message: "Chaîne introuvable" } }), "Chaîne introuvable");
assert.equal(
  player._tvPlaybackError({ message: "Unable to update the stream in go2rtc" }),
  "Le flux TV ne démarre pas dans go2rtc."
);
assert.doesNotMatch(player._tvPlaybackError({ message: "Unable to update the stream in go2rtc" }), /Unable to update/);
const rawGo2rtc = "webrtc: streams: exec/rtsp method DESCRIBE failed: 404 (Not Found) Error opening input file rtsp://127.0.0.1:18554/freebox_homexa_entry?audio&source=ffmpeg:freebox_homexa_entry";
assert.equal(player._tvPlaybackError({ message: rawGo2rtc }), "Le flux TV ne démarre pas dans go2rtc.");
assert.doesNotMatch(player._tvPlaybackError({ message: rawGo2rtc }), /127\.0\.0\.1|rtsp:\/\/|freebox_homexa_entry|DESCRIBE/);
assert.equal(player._tvPlaybackError({ message: "something unexpected from the backend" }), "La lecture de cette chaîne a échoué.");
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

  const webrtcCalls = [];
  class FakePeer {
    constructor(config) {
      this.config = config;
      this.localDescription = null;
    }
    addTransceiver() {}
    async createOffer() { return { type: "offer", sdp: "v=0" }; }
    async setLocalDescription(offer) { this.localDescription = offer; }
    async setRemoteDescription() {}
    async addIceCandidate() {}
    close() { this.closed = true; }
  }
  context.RTCPeerConnection = FakePeer;
  context.MediaStream = class {
    constructor() { this.tracks = []; }
    addTrack(track) { this.tracks.push(track); }
  };
  const webrtcPlayer = Object.create(Card.prototype);
  webrtcPlayer._els = {
    playerOverlay: { hidden: true },
    playerTitle: { textContent: "" },
    playerStatus: { hidden: true, textContent: "" },
    playerVideo: {
      play: async function () { this.paused = false; },
      pause() { this.paused = true; },
      load() {},
      removeAttribute() {},
      addEventListener() {},
      removeEventListener() {},
      srcObject: null,
      paused: true,
      videoWidth: 640,
      readyState: 2,
      currentTime: 1,
    },
  };
  webrtcPlayer._ensureDom = () => {};
  webrtcPlayer._hass = {
    connection: {
      sendMessagePromise: async (msg) => {
        webrtcCalls.push(msg.type);
        if (msg.type === "freebox_homexa/tv_stream_start") {
          return { mode: "webrtc", entity_id: "camera.freebox_tv_home_assistant" };
        }
        if (msg.type === "camera/webrtc/get_client_config") {
          return { configuration: { iceServers: [] } };
        }
        return {};
      },
      subscribeMessage: async (callback, msg) => {
        webrtcCalls.push(msg.type);
        callback({ type: "session", session_id: "sess-1" });
        callback({ type: "answer", answer: "v=0 answer" });
        return () => { webrtcCalls.push("unsub"); };
      },
    },
  };
  webrtcPlayer._waitForTvFrames = async () => {};
  await webrtcPlayer._playInHomeAssistant("France2.fr", "France 2");
  webrtcPlayer._els.playerVideo.paused = false;
  assert.equal(webrtcPlayer._els.playerStatus.hidden, true);
  assert.ok(webrtcCalls.includes("camera/webrtc/get_client_config"));
  assert.ok(webrtcCalls.includes("camera/webrtc/offer"));
  assert.equal(webrtcPlayer._tvWebrtcSession, "sess-1");
  webrtcPlayer._stopTvPlayerMedia();
  assert.ok(webrtcCalls.includes("unsub"));
  assert.equal(webrtcPlayer._tvPeer, null);

  const vlcPlayer = Object.create(Card.prototype);
  const playlist = "http://ha.local/api/freebox_homexa/tv_vlc/token-demo";
  context.navigator = { userAgent: "Mozilla/5.0 (iPhone; CPU iPhone OS 18_7 like Mac OS X)", platform: "iPhone", maxTouchPoints: 5 };
  assert.equal(
    vlcPlayer._vlcOpenUrl(playlist),
    "vlc-x-callback://x-callback-url/stream?url=" + encodeURIComponent(playlist)
  );
  context.navigator = { userAgent: androidUa, platform: "Linux armv8l", maxTouchPoints: 5 };
  assert.match(vlcPlayer._vlcOpenUrl(playlist), /^intent:\/\/ha\.local\/api\/freebox_homexa\/tv_vlc\/token-demo/);
  assert.match(vlcPlayer._vlcOpenUrl(playlist), /package=org\.videolan\.vlc/);
  assert.match(vlcPlayer._vlcOpenUrl(playlist), /scheme=http/);
  context.navigator = { userAgent: "Mozilla/5.0 (X11; Linux x86_64)", platform: "Linux x86_64", maxTouchPoints: 0 };
  assert.equal(vlcPlayer._vlcPlatform(), "desktop");
  assert.equal(vlcPlayer._vlcFailureAllowsFallback({ message: "antenne TNT branchée" }), false);
  assert.equal(vlcPlayer._vlcFailureAllowsFallback({ message: "codec audio" }), true);

  const actions = {
    children: [],
    innerHTML: "",
    appendChild(node) { this.children.push(node); return node; },
  };
  vlcPlayer._els = {
    playerVlc: { hidden: true },
    playerVlcNote: { textContent: "" },
    playerVlcActions: actions,
    playerStatus: { hidden: true, textContent: "" },
  };
  vlcPlayer._hass = {
    connection: {
      sendMessagePromise: async (msg) => {
        assert.equal(msg.type, "freebox_homexa/tv_stream_vlc");
        return { playlist: "/api/freebox_homexa/tv_vlc/token-demo" };
      },
    },
  };
  context.navigator = { userAgent: "Mozilla/5.0 (iPhone; CPU iPhone OS 18_7 like Mac OS X)", platform: "iPhone", maxTouchPoints: 5 };
  await vlcPlayer._offerPlaybackFallbacks("France2.fr", { message: "Home Assistant n'a pas pu convertir ce flux TV en HLS. Le codec audio ou les horodatages ne sont pas pris en charge." });
  assert.equal(vlcPlayer._els.playerVlc.hidden, false);
  assert.equal(actions.children.length, 2);
  assert.equal(actions.children[0].textContent, "Ouvrir Free TV");
  assert.equal(actions.children[0].href, "https://tv.free.fr");
  assert.equal(actions.children[1].textContent, "Ouvrir dans VLC");
  assert.match(actions.children[1].href, /^vlc-x-callback:/);
  assert.match(actions.children[1].href, /tv_vlc/);
  assert.doesNotMatch(actions.children[1].href, /rtsp/);
  assert.match(vlcPlayer._els.playerVlcNote.textContent, /VLC lit le flux Freebox/);
  actions.children = [];
  await vlcPlayer._offerPlaybackFallbacks("TF1.fr", { message: "Cette chaîne nécessite une antenne TNT branchée sur le Player." });
  assert.equal(actions.children.length, 1);
  assert.equal(actions.children[0].textContent, "Ouvrir Free TV");
  assert.equal(actions.children[0].href, "https://tv.free.fr");
  assert.equal(vlcPlayer._els.playerVlcNote.textContent, "Free TV ouvre le site officiel.");
  assert.doesNotMatch(vlcPlayer._els.playerVlcNote.textContent, /VLC/);

  const playingPlayer = Object.create(Card.prototype);
  playingPlayer._els = {
    playerOverlay: { hidden: true },
    playerTitle: { textContent: "" },
    playerStatus: { hidden: true, textContent: "" },
    playerVlc: { hidden: false },
    playerVlcActions: { innerHTML: "", children: [], appendChild() {} },
    playerVlcNote: { textContent: "" },
    playerVideo: {
      play: async function () { this.paused = false; },
      pause() { this.paused = true; },
      load() {},
      removeAttribute() {},
      addEventListener() {},
      removeEventListener() {},
      srcObject: null,
      paused: true,
      videoWidth: 640,
      readyState: 2,
      currentTime: 1,
    },
  };
  playingPlayer._ensureDom = () => {};
  playingPlayer._hass = webrtcPlayer._hass;
  playingPlayer._playWebrtc = async () => {
    playingPlayer._els.playerVideo.paused = false;
    playingPlayer._els.playerVideo.currentTime = 2;
  };
  playingPlayer._tvStallMs = 50;
  await playingPlayer._playInHomeAssistant("France2.fr", "France 2");
  assert.equal(playingPlayer._els.playerStatus.hidden, true);
  assert.equal(playingPlayer._els.playerVlc.hidden, true);
  assert.notEqual(playingPlayer._els.playerStatus.textContent, "Lecture interrompue");
  playingPlayer._stopTvPlayerMedia();

  const framePlayer = Object.create(Card.prototype);
  framePlayer._tvHlsAbort = false;
  const started = Date.now();
  await assert.rejects(
    () => framePlayer._waitForTvFrames({ videoWidth: 0, readyState: 0, currentTime: 0, paused: true }),
    /Aucune image reçue/
  );
  assert.ok(Date.now() - started >= 14000);
  console.log("tnt tv playback ok");
})().catch((err) => {
  console.error(err);
  process.exit(1);
});

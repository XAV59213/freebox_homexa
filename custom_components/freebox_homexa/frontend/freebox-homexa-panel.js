/**
 * Panneau latéral « Freebox Homexa » pour Home Assistant.
 * Design adapted from XAV59213/chauffage (electric_heater panel).
 * Tableau de bord : états Home Assistant, historique via history/history_during_period,
 * journal d'appels via la commande existante freebox_homexa/calls. Aucun identifiant.
 * Thèmes clair et sombre (variables CSS HA), mise en page responsive et mode étroit.
 */
(() => {
  const DOMAIN = "freebox_homexa";
  const LANGS = ["fr", "en", "de", "it", "nl"];

  const I18N = {
    en: {
      subtitle: "Freebox dashboard",
      connected: "Connected",
      disconnected: "Unreachable",
      unknown: "Unknown",
      download: "Download",
      upload: "Upload",
      devicesOnline: "Devices online",
      missed: "Missed calls",
      alerts: "Alerts",
      noAlerts: "No active alert",
      server: "Freebox Server",
      bandwidth: "Bandwidth, last hour",
      historyEmpty: "History will appear when recorder has samples.",
      connection: "Connection",
      ipv4: "External IP",
      uptime: "Uptime",
      temperatures: "Temperatures",
      fans: "Fans",
      disks: "Disks",
      wifi: "Wi-Fi",
      wifiOn: "Wi-Fi on",
      wifiOff: "Wi-Fi off",
      networks: "Networks",
      clients: "Clients",
      devices: "Connected devices",
      search: "Search a device",
      filterAll: "All",
      filterOnline: "Online",
      filterOffline: "Offline",
      online: "Online",
      offline: "Offline",
      noDevice: "No device matches this filter.",
      phone: "Phone",
      recentCalls: "Recent calls",
      voicemail: "Voicemail",
      unread: "Unread",
      noCalls: "No recent call.",
      noVoicemail: "No voicemail.",
      callsUnavailable: "Call log unavailable.",
      hiddenNumber: "Number hidden",
      player: "Player and TV",
      noPlayer: "No Player detected.",
      home: "Freebox Home",
      alarm: "Alarm",
      noHome: "No Home device.",
      repeaters: "Repeaters",
      noRepeater: "No repeater.",
      pvr: "TV recordings",
      noPvr: "No scheduled recording.",
      actions: "Actions",
      reboot: "Restart Freebox",
      reload: "Reload Homexa",
      wifiToggle: "Toggle Wi-Fi",
      markRead: "Mark calls as read",
      ringFxs: "Ring FXS",
      stopFxs: "Stop FXS ring",
      confirmTitle: "Confirm this action",
      confirmReboot: "Restart the Freebox? The network will drop for a few minutes.",
      confirmReload: "Reload Freebox Homexa? Entities will be unavailable briefly.",
      confirmWifiOff: "Turn Wi-Fi off? Wireless clients will disconnect.",
      confirm: "Confirm",
      cancel: "Cancel",
      entry: "Freebox",
      empty: "No Freebox Homexa entity is available yet.",
      emptyHint: "Add the integration, then enable this panel in its options.",
      menu: "Menu",
      live: "Live",
      playing: "Playing",
      paused: "Paused",
      idle: "Idle",
      off: "Off",
      standby: "Standby",
      on: "On",
      armed_home: "Armed home",
      armed_away: "Armed away",
      disarmed: "Disarmed",
      triggered: "Triggered",
      open: "Open",
      closed: "Closed",
      unavailable: "Unavailable",
      problem: "Problem",
      more: "Details",
    },
    fr: {
      subtitle: "Tableau de bord Freebox",
      connected: "Connectée",
      disconnected: "Injoignable",
      unknown: "Inconnu",
      download: "Téléchargement",
      upload: "Envoi",
      devicesOnline: "Appareils en ligne",
      missed: "Appels manqués",
      alerts: "Alertes",
      noAlerts: "Aucune alerte active",
      server: "Freebox Server",
      bandwidth: "Débits, dernière heure",
      historyEmpty: "L'historique apparaîtra dès que l'enregistreur aura des points.",
      connection: "Connexion",
      ipv4: "IP externe",
      uptime: "Durée de fonctionnement",
      temperatures: "Températures",
      fans: "Ventilateurs",
      disks: "Disques",
      wifi: "Wi-Fi",
      wifiOn: "Wi-Fi activé",
      wifiOff: "Wi-Fi désactivé",
      networks: "Réseaux",
      clients: "Clients",
      devices: "Appareils connectés",
      search: "Rechercher un appareil",
      filterAll: "Tous",
      filterOnline: "En ligne",
      filterOffline: "Hors ligne",
      online: "En ligne",
      offline: "Hors ligne",
      noDevice: "Aucun appareil pour ce filtre.",
      phone: "Téléphone",
      recentCalls: "Derniers appels",
      voicemail: "Messagerie",
      unread: "Non lus",
      noCalls: "Aucun appel récent.",
      noVoicemail: "Aucun message vocal.",
      callsUnavailable: "Journal d'appels indisponible.",
      hiddenNumber: "Numéro masqué",
      player: "Player et TV",
      noPlayer: "Aucun Player détecté.",
      home: "Freebox Home",
      alarm: "Alarme",
      noHome: "Aucun appareil Home.",
      repeaters: "Répéteurs",
      noRepeater: "Aucun répéteur.",
      pvr: "Enregistrements TV",
      noPvr: "Aucun enregistrement programmé.",
      actions: "Actions",
      reboot: "Redémarrer la Freebox",
      reload: "Recharger Homexa",
      wifiToggle: "Basculer le Wi-Fi",
      markRead: "Marquer les appels comme lus",
      ringFxs: "Faire sonner le FXS",
      stopFxs: "Arrêter la sonnerie FXS",
      confirmTitle: "Confirmer cette action",
      confirmReboot: "Redémarrer la Freebox ? Le réseau sera coupé quelques minutes.",
      confirmReload: "Recharger Freebox Homexa ? Les entités seront brièvement indisponibles.",
      confirmWifiOff: "Couper le Wi-Fi ? Les clients sans fil seront déconnectés.",
      confirm: "Confirmer",
      cancel: "Annuler",
      entry: "Freebox",
      empty: "Aucune entité Freebox Homexa n'est encore disponible.",
      emptyHint: "Ajoutez l'intégration, puis activez ce panneau dans ses options.",
      menu: "Menu",
      live: "Direct",
      playing: "Lecture",
      paused: "Pause",
      idle: "Inactif",
      off: "Éteint",
      standby: "Veille",
      on: "Allumé",
      armed_home: "Armé présent",
      armed_away: "Armé absent",
      disarmed: "Désarmé",
      triggered: "Déclenchée",
      open: "Ouvert",
      closed: "Fermé",
      unavailable: "Indisponible",
      problem: "Problème",
      more: "Détails",
    },
    de: {
      subtitle: "Freebox-Übersicht",
      connected: "Verbunden",
      disconnected: "Nicht erreichbar",
      unknown: "Unbekannt",
      download: "Download",
      upload: "Upload",
      devicesOnline: "Geräte online",
      missed: "Verpasste Anrufe",
      alerts: "Warnungen",
      noAlerts: "Keine aktive Warnung",
      server: "Freebox Server",
      bandwidth: "Datenrate, letzte Stunde",
      historyEmpty: "Der Verlauf erscheint, sobald der Recorder Werte hat.",
      connection: "Verbindung",
      ipv4: "Externe IP",
      uptime: "Laufzeit",
      temperatures: "Temperaturen",
      fans: "Lüfter",
      disks: "Datenträger",
      wifi: "WLAN",
      wifiOn: "WLAN ein",
      wifiOff: "WLAN aus",
      networks: "Netze",
      clients: "Clients",
      devices: "Verbundene Geräte",
      search: "Gerät suchen",
      filterAll: "Alle",
      filterOnline: "Online",
      filterOffline: "Offline",
      online: "Online",
      offline: "Offline",
      noDevice: "Kein Gerät für diesen Filter.",
      phone: "Telefon",
      recentCalls: "Letzte Anrufe",
      voicemail: "Sprachnachrichten",
      unread: "Ungelesen",
      noCalls: "Kein aktueller Anruf.",
      noVoicemail: "Keine Sprachnachricht.",
      callsUnavailable: "Anrufliste nicht verfügbar.",
      hiddenNumber: "Nummer ausgeblendet",
      player: "Player und TV",
      noPlayer: "Kein Player erkannt.",
      home: "Freebox Home",
      alarm: "Alarm",
      noHome: "Kein Home-Gerät.",
      repeaters: "Repeater",
      noRepeater: "Kein Repeater.",
      pvr: "TV-Aufnahmen",
      noPvr: "Keine geplante Aufnahme.",
      actions: "Aktionen",
      reboot: "Freebox neu starten",
      reload: "Homexa neu laden",
      wifiToggle: "WLAN umschalten",
      markRead: "Anrufe als gelesen markieren",
      ringFxs: "FXS klingeln lassen",
      stopFxs: "FXS-Klingeln stoppen",
      confirmTitle: "Diese Aktion bestätigen",
      confirmReboot: "Freebox neu starten? Das Netz fällt einige Minuten aus.",
      confirmReload: "Freebox Homexa neu laden? Entitäten sind kurz nicht verfügbar.",
      confirmWifiOff: "WLAN ausschalten? Drahtlose Clients werden getrennt.",
      confirm: "Bestätigen",
      cancel: "Abbrechen",
      entry: "Freebox",
      empty: "Noch keine Freebox-Homexa-Entität verfügbar.",
      emptyHint: "Integration hinzufügen und dieses Panel in den Optionen aktivieren.",
      menu: "Menü",
      live: "Live",
      playing: "Wiedergabe",
      paused: "Pause",
      idle: "Bereit",
      off: "Aus",
      standby: "Standby",
      on: "Ein",
      armed_home: "Scharf zu Hause",
      armed_away: "Scharf abwesend",
      disarmed: "Unscharf",
      triggered: "Ausgelöst",
      open: "Offen",
      closed: "Geschlossen",
      unavailable: "Nicht verfügbar",
      problem: "Problem",
      more: "Details",
    },
    it: {
      subtitle: "Cruscotto Freebox",
      connected: "Connessa",
      disconnected: "Non raggiungibile",
      unknown: "Sconosciuto",
      download: "Download",
      upload: "Upload",
      devicesOnline: "Dispositivi online",
      missed: "Chiamate perse",
      alerts: "Avvisi",
      noAlerts: "Nessun avviso attivo",
      server: "Freebox Server",
      bandwidth: "Banda, ultima ora",
      historyEmpty: "La cronologia apparirà quando il recorder avrà dei punti.",
      connection: "Connessione",
      ipv4: "IP esterno",
      uptime: "Tempo di attività",
      temperatures: "Temperature",
      fans: "Ventole",
      disks: "Dischi",
      wifi: "Wi-Fi",
      wifiOn: "Wi-Fi attivo",
      wifiOff: "Wi-Fi spento",
      networks: "Reti",
      clients: "Client",
      devices: "Dispositivi connessi",
      search: "Cerca un dispositivo",
      filterAll: "Tutti",
      filterOnline: "Online",
      filterOffline: "Offline",
      online: "Online",
      offline: "Offline",
      noDevice: "Nessun dispositivo per questo filtro.",
      phone: "Telefono",
      recentCalls: "Chiamate recenti",
      voicemail: "Segreteria",
      unread: "Non letti",
      noCalls: "Nessuna chiamata recente.",
      noVoicemail: "Nessun messaggio vocale.",
      callsUnavailable: "Registro chiamate non disponibile.",
      hiddenNumber: "Numero nascosto",
      player: "Player e TV",
      noPlayer: "Nessun Player rilevato.",
      home: "Freebox Home",
      alarm: "Allarme",
      noHome: "Nessun dispositivo Home.",
      repeaters: "Ripetitori",
      noRepeater: "Nessun ripetitore.",
      pvr: "Registrazioni TV",
      noPvr: "Nessuna registrazione programmata.",
      actions: "Azioni",
      reboot: "Riavvia la Freebox",
      reload: "Ricarica Homexa",
      wifiToggle: "Attiva o disattiva il Wi-Fi",
      markRead: "Segna le chiamate come lette",
      ringFxs: "Fai squillare FXS",
      stopFxs: "Ferma lo squillo FXS",
      confirmTitle: "Conferma questa azione",
      confirmReboot: "Riavviare la Freebox? La rete resterà assente per alcuni minuti.",
      confirmReload: "Ricaricare Freebox Homexa? Le entità saranno brevemente non disponibili.",
      confirmWifiOff: "Spegnere il Wi-Fi? I client wireless verranno disconnessi.",
      confirm: "Conferma",
      cancel: "Annulla",
      entry: "Freebox",
      empty: "Nessuna entità Freebox Homexa è ancora disponibile.",
      emptyHint: "Aggiungi l'integrazione, poi attiva questo pannello nelle opzioni.",
      menu: "Menu",
      live: "Live",
      playing: "Riproduzione",
      paused: "Pausa",
      idle: "Inattivo",
      off: "Spento",
      standby: "Standby",
      on: "Acceso",
      armed_home: "Armato in casa",
      armed_away: "Armato fuori",
      disarmed: "Disarmato",
      triggered: "Attivato",
      open: "Aperto",
      closed: "Chiuso",
      unavailable: "Non disponibile",
      problem: "Problema",
      more: "Dettagli",
    },
    nl: {
      subtitle: "Freebox-overzicht",
      connected: "Verbonden",
      disconnected: "Onbereikbaar",
      unknown: "Onbekend",
      download: "Download",
      upload: "Upload",
      devicesOnline: "Apparaten online",
      missed: "Gemiste oproepen",
      alerts: "Meldingen",
      noAlerts: "Geen actieve melding",
      server: "Freebox Server",
      bandwidth: "Bandbreedte, laatste uur",
      historyEmpty: "Geschiedenis verschijnt zodra de recorder metingen heeft.",
      connection: "Verbinding",
      ipv4: "Extern IP",
      uptime: "Uptime",
      temperatures: "Temperaturen",
      fans: "Ventilatoren",
      disks: "Schijven",
      wifi: "Wi-Fi",
      wifiOn: "Wi-Fi aan",
      wifiOff: "Wi-Fi uit",
      networks: "Netwerken",
      clients: "Clients",
      devices: "Verbonden apparaten",
      search: "Zoek een apparaat",
      filterAll: "Alle",
      filterOnline: "Online",
      filterOffline: "Offline",
      online: "Online",
      offline: "Offline",
      noDevice: "Geen apparaat voor dit filter.",
      phone: "Telefoon",
      recentCalls: "Recente oproepen",
      voicemail: "Voicemail",
      unread: "Ongelezen",
      noCalls: "Geen recente oproep.",
      noVoicemail: "Geen voicemail.",
      callsUnavailable: "Oproepgeschiedenis niet beschikbaar.",
      hiddenNumber: "Nummer verborgen",
      player: "Player en tv",
      noPlayer: "Geen Player gevonden.",
      home: "Freebox Home",
      alarm: "Alarm",
      noHome: "Geen Home-apparaat.",
      repeaters: "Repeaters",
      noRepeater: "Geen repeater.",
      pvr: "Tv-opnames",
      noPvr: "Geen geplande opname.",
      actions: "Acties",
      reboot: "Freebox herstarten",
      reload: "Homexa herladen",
      wifiToggle: "Wi-Fi schakelen",
      markRead: "Oproepen als gelezen markeren",
      ringFxs: "FXS laten overgaan",
      stopFxs: "FXS-bel stoppen",
      confirmTitle: "Deze actie bevestigen",
      confirmReboot: "Freebox herstarten? Het netwerk valt enkele minuten weg.",
      confirmReload: "Freebox Homexa herladen? Entiteiten zijn kort niet beschikbaar.",
      confirmWifiOff: "Wi-Fi uitzetten? Draadloze clients worden verbroken.",
      confirm: "Bevestigen",
      cancel: "Annuleren",
      entry: "Freebox",
      empty: "Nog geen Freebox Homexa-entiteit beschikbaar.",
      emptyHint: "Voeg de integratie toe en zet dit paneel aan in de opties.",
      menu: "Menu",
      live: "Live",
      playing: "Afspelen",
      paused: "Pauze",
      idle: "Inactief",
      off: "Uit",
      standby: "Stand-by",
      on: "Aan",
      armed_home: "Ingeschakeld thuis",
      armed_away: "Ingeschakeld afwezig",
      disarmed: "Uitgeschakeld",
      triggered: "Geactiveerd",
      open: "Open",
      closed: "Dicht",
      unavailable: "Niet beschikbaar",
      problem: "Probleem",
      more: "Details",
    },
  };

  function langOf(hass) {
    const raw = (hass && (hass.language || (hass.locale && hass.locale.language))) || "en";
    const code = String(raw).toLowerCase().split(/[-_]/)[0];
    return LANGS.includes(code) ? code : "en";
  }

  function t(hass, key) {
    const pack = I18N[langOf(hass)] || I18N.en;
    return pack[key] || I18N.en[key] || key;
  }

  function esc(value) {
    return String(value ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function registry(hass, entityId) {
    return ((hass && hass.entities) || {})[entityId] || {};
  }

  function stateOf(hass, entityId) {
    if (!hass || !entityId || !hass.states) return null;
    return hass.states[entityId] || null;
  }

  function nameOf(hass, entityId) {
    const st = stateOf(hass, entityId);
    const friendly = st && st.attributes && st.attributes.friendly_name;
    return typeof friendly === "string" && friendly ? friendly : entityId;
  }

  function known(st) {
    return !!st && st.state !== "unavailable" && st.state !== "unknown" && st.state !== "";
  }

  function num(st) {
    if (!known(st)) return null;
    const value = Number(st.state);
    return Number.isFinite(value) ? value : null;
  }

  function unit(st, fallback) {
    const value = st && st.attributes && st.attributes.unit_of_measurement;
    return typeof value === "string" && value ? value : fallback;
  }

  function fmtRate(st) {
    const value = num(st);
    if (value === null) return "—";
    return `${value.toLocaleString(undefined, { maximumFractionDigits: 1 })} ${unit(st, "kB/s")}`;
  }

  function fmtUptime(st) {
    const value = num(st);
    if (value === null || value < 0) return "—";
    const seconds = Math.floor(value);
    const days = Math.floor(seconds / 86400);
    const hours = Math.floor((seconds % 86400) / 3600);
    const minutes = Math.floor((seconds % 3600) / 60);
    if (days) return `${days} d ${hours} h`;
    if (hours) return `${hours} h ${minutes} min`;
    return `${minutes} min`;
  }

  function ownIds(hass, entryId) {
    const states = (hass && hass.states) || {};
    const reg = (hass && hass.entities) || {};
    const hasRegistry = Object.keys(reg).length > 0;
    return Object.keys(states).filter((id) => {
      const row = reg[id];
      if (hasRegistry) {
        if (!row || row.platform !== DOMAIN) return false;
        if (entryId && row.config_entry_id && row.config_entry_id !== entryId) return false;
        return true;
      }
      return Boolean(states[id]);
    });
  }

  function entriesOf(hass) {
    const reg = (hass && hass.entities) || {};
    const ids = [];
    Object.keys(reg).forEach((entityId) => {
      const row = reg[entityId];
      if (!row || row.platform !== DOMAIN || !row.config_entry_id) return;
      if (!ids.includes(row.config_entry_id)) ids.push(row.config_entry_id);
    });
    return ids;
  }

  function findKey(hass, ids, keys) {
    return ids.find((id) => keys.includes(registry(hass, id).translation_key)) || "";
  }

  function findDomain(ids, domain) {
    return ids.filter((id) => id.startsWith(`${domain}.`));
  }

  function isOnlineTracker(st) {
    return !!st && (st.state === "home" || st.state === "on");
  }

  function discoverPanelData(hass, entryId) {
    const ids = ownIds(hass, entryId);
    const rateDown = findKey(hass, ids, ["rate_down"]);
    const rateUp = findKey(hass, ids, ["rate_up"]);
    const ipv4 = findKey(hass, ids, ["ipv4"]);
    const uptime = findKey(hass, ids, ["uptime"]);
    const missed = findKey(hass, ids, ["missed"]);
    const calls = findKey(hass, ids, ["calls_log"]) || ids.find((id) => {
      const st = stateOf(hass, id);
      return id.startsWith("sensor.") && st && st.attributes && st.attributes.icon === "mdi:phone-log";
    }) || "";
    const voicemail = findKey(hass, ids, ["voicemail_unread"]);
    const wifi = findKey(hass, ids, ["wifi"]) || ids.find((id) => id.startsWith("switch.") && /wifi/i.test(id)) || "";
    const reboot = findKey(hass, ids, ["reboot"]);
    const markRead = findKey(hass, ids, ["mark_calls_as_read"]);
    const ringStart = findKey(hass, ids, ["start_fxs_ring"]);
    const ringStop = findKey(hass, ids, ["stop_fxs_ring"]);
    const wifiBox = findKey(hass, ids, ["wifi_box"]);
    const temperatures = ids.filter((id) => {
      const st = stateOf(hass, id);
      return id.startsWith("sensor.") && st && st.attributes && st.attributes.device_class === "temperature";
    });
    const fans = ids.filter((id) => registry(hass, id).translation_key === "fan_rpm");
    const disks = ids.filter((id) => registry(hass, id).translation_key === "partition_free_space" || /espace_libre|free_space/i.test(id));
    const trackers = findDomain(ids, "device_tracker");
    const devices = trackers.map((id) => {
      const st = stateOf(hass, id);
      return {
        id,
        name: nameOf(hass, id),
        online: isOnlineTracker(st),
        state: st ? st.state : "unknown",
      };
    }).sort((a, b) => a.name.localeCompare(b.name));
    const repeaters = ids.filter((id) => registry(hass, id).translation_key === "repeater_online");
    const players = findDomain(ids, "media_player");
    const remotes = findDomain(ids, "remote");
    const alarms = findDomain(ids, "alarm_control_panel");
    const covers = findDomain(ids, "cover");
    const cameras = findDomain(ids, "camera");
    const homeBinary = ids.filter((id) => {
      if (!id.startsWith("binary_sensor.")) return false;
      const key = registry(hass, id).translation_key;
      return key === "tamper" || key === "pir" || key === "dws" || (!key && /pir|contact|porte|fenetre|window/i.test(id));
    });
    const pvr = ids.filter((id) => {
      const st = stateOf(hass, id);
      return st && st.attributes && typeof st.attributes.homexa_pvr === "string";
    });
    const alerts = [];
    ids.forEach((id) => {
      const st = stateOf(hass, id);
      if (!st) return;
      const key = registry(hass, id).translation_key;
      if (st.state === "unavailable" && (id === rateDown || id === wifi || id.startsWith("alarm_control_panel."))) {
        alerts.push({ id, title: nameOf(hass, id), detail: st.state, severity: "error" });
      }
      if (id.startsWith("binary_sensor.") && st.state === "on" && (key === "raid_degraded" || key === "tamper" || (st.attributes && st.attributes.device_class === "problem"))) {
        alerts.push({ id, title: nameOf(hass, id), detail: st.state, severity: "warn" });
      }
      if (id.startsWith("alarm_control_panel.") && st.state === "triggered") {
        alerts.push({ id, title: nameOf(hass, id), detail: st.state, severity: "error" });
      }
    });
    const downState = stateOf(hass, rateDown);
    const connected = Boolean(downState && downState.state !== "unavailable");
    return {
      ids,
      entries: entriesOf(hass),
      rateDown,
      rateUp,
      ipv4,
      uptime,
      missed,
      calls,
      voicemail,
      wifi,
      reboot,
      markRead,
      ringStart,
      ringStop,
      wifiBox,
      temperatures,
      fans,
      disks,
      devices,
      onlineCount: devices.filter((item) => item.online).length,
      repeaters,
      players,
      remotes,
      alarms,
      covers,
      cameras,
      homeBinary,
      pvr,
      alerts,
      connected,
    };
  }

  function spark(series, color) {
    if (!series || series.length < 2) return "";
    const width = 320;
    const height = 72;
    let min = series[0];
    let max = series[0];
    series.forEach((value) => {
      if (value < min) min = value;
      if (value > max) max = value;
    });
    const span = max - min || 1;
    const points = series.map((value, index) => {
      const x = (index / (series.length - 1)) * width;
      const y = height - 4 - ((value - min) / span) * (height - 8);
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    }).join(" ");
    return `<svg class="chart" viewBox="0 0 ${width} ${height}" preserveAspectRatio="none" aria-hidden="true"><polyline fill="none" stroke="${color}" stroke-width="2.5" points="${points}"></polyline></svg>`;
  }

  function historyValues(points) {
    const values = [];
    (points || []).forEach((point) => {
      if (!point) return;
      const raw = point.s !== undefined && point.s !== null ? point.s : point.state;
      const value = Number(raw);
      if (Number.isFinite(value)) values.push(value);
    });
    return values;
  }

  async function loadHistory(hass, entityId) {
    if (!hass || !entityId || typeof hass.callWS !== "function") return [];
    const end = new Date();
    const start = new Date(end.getTime() - 60 * 60 * 1000);
    try {
      const response = await hass.callWS({
        type: "history/history_during_period",
        start_time: start.toISOString(),
        end_time: end.toISOString(),
        entity_ids: [entityId],
        minimal_response: true,
        no_attributes: true,
      });
      if (response && Array.isArray(response[entityId])) return historyValues(response[entityId]);
      if (Array.isArray(response) && Array.isArray(response[0])) return historyValues(response[0]);
    } catch (err) {
      return [];
    }
    return [];
  }

  async function loadCalls(hass, entityId) {
    if (!hass || !entityId || typeof hass.callWS !== "function") return { calls: [], error: false };
    try {
      const response = await hass.callWS({
        type: "freebox_homexa/calls",
        entity_id: entityId,
        limit: 12,
        include_number: false,
      });
      return { calls: Array.isArray(response && response.calls) ? response.calls : [], error: false };
    } catch (err) {
      return { calls: [], error: true };
    }
  }

  function stateLabel(hass, st) {
    if (!st) return t(hass, "unknown");
    const key = st.state;
    const translated = t(hass, key);
    return translated === key ? st.state : translated;
  }

  function row(hass, entityId, value) {
    if (!entityId) return "";
    return `<button class="row" data-more="${esc(entityId)}"><span>${esc(nameOf(hass, entityId))}</span><strong>${esc(value)}</strong></button>`;
  }

  function renderPanelHtml(hass, data, view) {
    const title = view.title || "Freebox Homexa";
    const narrow = Boolean(view.narrow);
    if (!data.ids.length) {
      return `<div class="shell ${narrow ? "narrow" : ""}">
        <header class="topbar">${narrow ? `<button class="menu-btn" data-action="menu" aria-label="${esc(t(hass, "menu"))}">☰</button>` : ""}
          <div class="brand"><span class="brand-icon">▣</span><div><h1>${esc(title)}</h1><p class="sub">${esc(t(hass, "subtitle"))}</p></div></div>
        </header>
        <div class="card empty"><h2>${esc(t(hass, "empty"))}</h2><p>${esc(t(hass, "emptyHint"))}</p></div>
      </div>`;
    }

    const down = stateOf(hass, data.rateDown);
    const up = stateOf(hass, data.rateUp);
    const missed = stateOf(hass, data.missed);
    const query = (view.query || "").toLowerCase();
    const filter = view.filter || "all";
    const devices = data.devices.filter((item) => {
      if (filter === "online" && !item.online) return false;
      if (filter === "offline" && item.online) return false;
      return !query || item.name.toLowerCase().includes(query);
    });
    const entries = data.entries;
    const entryTabs = entries.length > 1
      ? `<nav class="tabs">${entries.map((id, index) => `<button class="tab ${id === view.entryId ? "active" : ""}" data-entry="${esc(id)}">${esc(t(hass, "entry"))} ${index + 1}</button>`).join("")}</nav>`
      : "";

    const kpis = `<section class="kpi-grid">
      <div class="kpi ${data.connected ? "kpi-ok" : "kpi-alert"}"><div class="kpi-label">${esc(t(hass, "connection"))}</div><div class="kpi-value">${esc(data.connected ? t(hass, "connected") : t(hass, "disconnected"))}</div><div class="kpi-sub">${esc(fmtUptime(stateOf(hass, data.uptime)))}</div></div>
      <div class="kpi"><div class="kpi-label">${esc(t(hass, "download"))}</div><div class="kpi-value">${esc(fmtRate(down))}</div><div class="kpi-sub">${esc(t(hass, "upload"))} ${esc(fmtRate(up))}</div></div>
      <div class="kpi"><div class="kpi-label">${esc(t(hass, "devicesOnline"))}</div><div class="kpi-value">${data.onlineCount} <span class="kpi-dim">/ ${data.devices.length}</span></div><div class="kpi-sub">${esc(t(hass, "devices"))}</div></div>
      <div class="kpi ${data.alerts.length ? "kpi-alert" : "kpi-ok"}"><div class="kpi-label">${esc(t(hass, "alerts"))}</div><div class="kpi-value">${data.alerts.length}</div><div class="kpi-sub">${esc(data.alerts.length ? t(hass, "problem") : t(hass, "noAlerts"))}</div></div>
    </section>`;

    const alerts = data.alerts.length
      ? `<section class="alerts">${data.alerts.map((item) => `<button class="alert ${item.severity === "error" ? "sev-error" : "sev-warn"}" data-more="${esc(item.id)}"><strong>${esc(item.title)}</strong><span>${esc(item.detail)}</span></button>`).join("")}</section>`
      : "";

    const chartDown = spark(view.historyDown, "var(--primary-color, #03a9f4)");
    const chartUp = spark(view.historyUp, "var(--success-color, #22c55e)");
    const server = `<section class="card">
      <div class="card-title">${esc(t(hass, "server"))}</div>
      ${row(hass, data.ipv4, known(stateOf(hass, data.ipv4)) ? stateOf(hass, data.ipv4).state : "—")}
      ${row(hass, data.uptime, fmtUptime(stateOf(hass, data.uptime)))}
      ${row(hass, data.rateDown, fmtRate(down))}
      ${row(hass, data.rateUp, fmtRate(up))}
      <div class="chart-wrap"><div class="muted">${esc(t(hass, "bandwidth"))}</div>${chartDown || chartUp ? `${chartDown}${chartUp}` : `<p class="muted">${esc(t(hass, "historyEmpty"))}</p>`}</div>
      ${data.temperatures.length ? `<div class="muted">${esc(t(hass, "temperatures"))}</div>${data.temperatures.map((id) => row(hass, id, known(stateOf(hass, id)) ? `${stateOf(hass, id).state} ${unit(stateOf(hass, id), "°C")}` : "—")).join("")}` : ""}
      ${data.fans.length ? `<div class="muted">${esc(t(hass, "fans"))}</div>${data.fans.map((id) => row(hass, id, known(stateOf(hass, id)) ? `${stateOf(hass, id).state} ${unit(stateOf(hass, id), "rpm")}` : "—")).join("")}` : ""}
      ${data.disks.length ? `<div class="muted">${esc(t(hass, "disks"))}</div>${data.disks.map((id) => row(hass, id, known(stateOf(hass, id)) ? `${stateOf(hass, id).state} ${unit(stateOf(hass, id), "%")}` : "—")).join("")}` : ""}
    </section>`;

    const wifiState = stateOf(hass, data.wifi);
    const wifiBox = stateOf(hass, data.wifiBox);
    const bss = wifiBox && wifiBox.attributes && Array.isArray(wifiBox.attributes.bss) ? wifiBox.attributes.bss : [];
    const wifi = `<section class="card">
      <div class="card-head"><div class="card-title">${esc(t(hass, "wifi"))}</div>
        ${data.wifi ? `<button class="toggle ${wifiState && wifiState.state === "on" ? "on" : ""}" data-action="wifi" data-entity="${esc(data.wifi)}" aria-label="${esc(t(hass, "wifiToggle"))}"><span class="knob"></span></button>` : ""}
      </div>
      <p class="muted">${esc(wifiState && wifiState.state === "on" ? t(hass, "wifiOn") : t(hass, "wifiOff"))}</p>
      ${row(hass, data.wifiBox, wifiBox ? stateLabel(hass, wifiBox) : "—")}
      ${bss.length ? `<div class="muted">${esc(t(hass, "networks"))}</div>${bss.map((item) => `<div class="row static"><span>${esc(item.ssid || item.name || "Wi-Fi")}</span><strong>${esc(item.band || item.phy_rx || "")}</strong></div>`).join("")}` : ""}
      ${wifiBox && wifiBox.attributes && wifiBox.attributes.clients !== undefined ? `<div class="row static"><span>${esc(t(hass, "clients"))}</span><strong>${esc(wifiBox.attributes.clients)}</strong></div>` : ""}
    </section>`;

    const deviceHtml = `<section class="card">
      <div class="card-title">${esc(t(hass, "devices"))}</div>
      <div class="toolbar">
        <input class="search" data-search="1" value="${esc(view.query || "")}" placeholder="${esc(t(hass, "search"))}" />
        <div class="pills">
          <button class="pill ${filter === "all" ? "selected" : ""}" data-filter="all">${esc(t(hass, "filterAll"))}</button>
          <button class="pill ${filter === "online" ? "selected" : ""}" data-filter="online">${esc(t(hass, "filterOnline"))}</button>
          <button class="pill ${filter === "offline" ? "selected" : ""}" data-filter="offline">${esc(t(hass, "filterOffline"))}</button>
        </div>
      </div>
      ${devices.length ? devices.map((item) => `<button class="row" data-more="${esc(item.id)}"><span>${esc(item.name)}</span><strong class="${item.online ? "ok" : "dim"}">${esc(item.online ? t(hass, "online") : t(hass, "offline"))}</strong></button>`).join("") : `<p class="muted">${esc(t(hass, "noDevice"))}</p>`}
    </section>`;

    const callRows = (view.calls || []).map((call) => {
      const label = call.name && call.name !== "Inconnu" ? call.name : (call.number || t(hass, "hiddenNumber"));
      return `<div class="row static"><span>${esc(label)} · ${esc(call.type || "")}</span><strong>${esc(call.new ? t(hass, "unread") : "")}</strong></div>`;
    }).join("");
    const vm = stateOf(hass, data.voicemail);
    const messages = vm && vm.attributes && Array.isArray(vm.attributes.messages) ? vm.attributes.messages : [];
    const phone = `<section class="card">
      <div class="card-title">${esc(t(hass, "phone"))}</div>
      ${row(hass, data.missed, missed ? missed.state : "—")}
      <div class="muted">${esc(t(hass, "recentCalls"))}</div>
      ${view.callsError ? `<p class="muted">${esc(t(hass, "callsUnavailable"))}</p>` : (callRows || `<p class="muted">${esc(t(hass, "noCalls"))}</p>`)}
      <div class="muted">${esc(t(hass, "voicemail"))} · ${esc(vm ? vm.state : "—")} ${esc(t(hass, "unread"))}</div>
      ${messages.length ? messages.slice(0, 6).map((item) => {
        const when = item.date ? new Date(item.date) : null;
        const label = when && !Number.isNaN(when.getTime()) ? when.toLocaleString() : (item.date || "");
        return `<div class="row static"><span>${esc(label)}</span><strong>${esc(item.read ? "" : t(hass, "unread"))}</strong></div>`;
      }).join("") : `<p class="muted">${esc(t(hass, "noVoicemail"))}</p>`}
    </section>`;

    const players = `<section class="card">
      <div class="card-title">${esc(t(hass, "player"))}</div>
      ${data.players.length ? data.players.map((id) => {
        const st = stateOf(hass, id);
        const source = st && st.attributes && st.attributes.source ? ` · ${st.attributes.source}` : "";
        return row(hass, id, `${stateLabel(hass, st)}${source}`);
      }).join("") : `<p class="muted">${esc(t(hass, "noPlayer"))}</p>`}
    </section>`;

    const homeItems = [...data.alarms, ...data.covers, ...data.cameras, ...data.homeBinary];
    const home = `<section class="card">
      <div class="card-title">${esc(t(hass, "home"))}</div>
      ${data.alarms.map((id) => {
        const st = stateOf(hass, id);
        return `<div class="home-alarm"><div class="row static"><span>${esc(nameOf(hass, id))}</span><strong>${esc(stateLabel(hass, st))}</strong></div>
          <div class="pills">
            <button class="pill" data-service="alarm_control_panel" data-svc="alarm_arm_home" data-entity="${esc(id)}">${esc(t(hass, "armed_home"))}</button>
            <button class="pill" data-service="alarm_control_panel" data-svc="alarm_arm_away" data-entity="${esc(id)}">${esc(t(hass, "armed_away"))}</button>
            <button class="pill" data-service="alarm_control_panel" data-svc="alarm_disarm" data-entity="${esc(id)}">${esc(t(hass, "disarmed"))}</button>
          </div></div>`;
      }).join("")}
      ${[...data.covers, ...data.cameras, ...data.homeBinary].map((id) => row(hass, id, stateLabel(hass, stateOf(hass, id)))).join("")}
      ${homeItems.length ? "" : `<p class="muted">${esc(t(hass, "noHome"))}</p>`}
    </section>`;

    const repeaters = `<section class="card">
      <div class="card-title">${esc(t(hass, "repeaters"))}</div>
      ${data.repeaters.length ? data.repeaters.map((id) => row(hass, id, stateLabel(hass, stateOf(hass, id)))).join("") : `<p class="muted">${esc(t(hass, "noRepeater"))}</p>`}
    </section>`;

    const pvrRecords = [];
    data.pvr.forEach((id) => {
      const st = stateOf(hass, id);
      const records = st && st.attributes && Array.isArray(st.attributes.records) ? st.attributes.records : [];
      records.forEach((record) => pvrRecords.push(record));
    });
    const pvr = data.pvr.length ? `<section class="card">
      <div class="card-title">${esc(t(hass, "pvr"))}</div>
      ${pvrRecords.length ? pvrRecords.slice(0, 8).map((record) => `<div class="row static"><span>${esc(record.name || "")}</span><strong>${esc(record.channel_name || record.state || "")}</strong></div>`).join("") : `<p class="muted">${esc(t(hass, "noPvr"))}</p>`}
    </section>` : "";

    const actions = `<section class="card">
      <div class="card-title">${esc(t(hass, "actions"))}</div>
      <div class="pills">
        ${data.reboot ? `<button class="pill danger" data-confirm="reboot" data-entity="${esc(data.reboot)}">${esc(t(hass, "reboot"))}</button>` : ""}
        <button class="pill danger" data-confirm="reload">${esc(t(hass, "reload"))}</button>
        ${data.wifi ? `<button class="pill" data-action="wifi" data-entity="${esc(data.wifi)}">${esc(t(hass, "wifiToggle"))}</button>` : ""}
        ${data.markRead ? `<button class="pill" data-press="${esc(data.markRead)}">${esc(t(hass, "markRead"))}</button>` : ""}
        ${data.ringStart ? `<button class="pill" data-press="${esc(data.ringStart)}">${esc(t(hass, "ringFxs"))}</button>` : ""}
        ${data.ringStop ? `<button class="pill" data-press="${esc(data.ringStop)}">${esc(t(hass, "stopFxs"))}</button>` : ""}
      </div>
    </section>`;

    const dialog = view.confirm ? `<div class="modal"><div class="dialog card">
      <h2>${esc(t(hass, "confirmTitle"))}</h2>
      <p>${esc(t(hass, view.confirm === "reboot" ? "confirmReboot" : view.confirm === "reload" ? "confirmReload" : "confirmWifiOff"))}</p>
      <div class="pills"><button class="pill danger" data-action="confirm-yes">${esc(t(hass, "confirm"))}</button><button class="pill" data-action="confirm-no">${esc(t(hass, "cancel"))}</button></div>
    </div></div>` : "";

    return `<div class="shell ${narrow ? "narrow" : ""}">
      <header class="topbar">
        <div class="topbar-left">
          ${narrow ? `<button class="menu-btn" data-action="menu" aria-label="${esc(t(hass, "menu"))}">☰</button>` : ""}
          <div class="brand"><span class="brand-icon">▣</span><div><h1>${esc(title)}</h1><p class="sub">${esc(t(hass, "subtitle"))}</p></div></div>
        </div>
        <div class="live-pill"><span class="live-dot ${data.connected ? "" : "off"}"></span>${esc(t(hass, "live"))}</div>
      </header>
      ${entryTabs}${kpis}${alerts}
      <div class="grid">${server}${wifi}${deviceHtml}${phone}${players}${home}${repeaters}${pvr}${actions}</div>
      ${dialog}
    </div>`;
  }

  const PANEL_CSS = `
    :host { display: block; min-height: 100%; background: var(--primary-background-color, #f6f7f9); color: var(--primary-text-color, #1a202c); }
    .shell { display: flex; flex-direction: column; gap: 16px; padding: 20px 20px 40px; box-sizing: border-box; max-width: 1280px; margin: 0 auto; }
    .topbar, .card-head, .toolbar, .topbar-left { display: flex; align-items: center; gap: 12px; }
    .topbar, .card-head { justify-content: space-between; flex-wrap: wrap; }
    .menu-btn, .pill, .tab, .toggle { cursor: pointer; }
    .menu-btn { width: 40px; height: 40px; border-radius: 10px; border: 1px solid var(--divider-color, rgba(128,128,128,.22)); background: var(--card-background-color, #fff); color: inherit; }
    .brand { display: flex; align-items: center; gap: 12px; }
    .brand-icon { width: 44px; height: 44px; border-radius: 14px; display: grid; place-items: center; background: linear-gradient(135deg, #ef4444, #b91c1c); color: #fff; font-size: 20px; }
    h1 { margin: 0; font-size: 22px; } h2 { margin: 0 0 8px; font-size: 17px; }
    .sub, .muted, .kpi-sub, .kpi-label { color: var(--secondary-text-color, #64748b); }
    .sub { margin: 2px 0 0; font-size: 12.5px; }
    .live-pill { display: inline-flex; align-items: center; gap: 8px; padding: 6px 14px; border-radius: 999px; background: var(--card-background-color, #fff); border: 1px solid var(--divider-color, rgba(128,128,128,.2)); font-weight: 600; }
    .live-dot { width: 8px; height: 8px; border-radius: 50%; background: var(--success-color, #22c55e); }
    .live-dot.off { background: var(--error-color, #ef4444); }
    .kpi-grid, .grid { display: grid; gap: 14px; }
    .kpi-grid { grid-template-columns: repeat(4, minmax(0, 1fr)); }
    .grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    .kpi, .card { background: var(--card-background-color, #fff); border: 1px solid var(--divider-color, rgba(128,128,128,.18)); border-radius: 16px; padding: 16px 18px; box-shadow: var(--ha-card-box-shadow, 0 2px 8px rgba(15,23,42,.04)); }
    .kpi-label { font-size: 12px; font-weight: 700; text-transform: uppercase; letter-spacing: .04em; }
    .kpi-value { font-size: 24px; font-weight: 800; margin: 6px 0 2px; }
    .kpi-dim { font-size: 15px; font-weight: 500; color: var(--secondary-text-color, #64748b); }
    .kpi-ok { border-left: 4px solid var(--success-color, #22c55e); }
    .kpi-alert { border-left: 4px solid var(--warning-color, #f59e0b); }
    .card-title { font-size: 14px; font-weight: 700; margin-bottom: 10px; }
    .row { width: 100%; display: flex; justify-content: space-between; gap: 10px; padding: 9px 0; border: 0; border-top: 1px solid var(--divider-color, rgba(128,128,128,.14)); background: transparent; color: inherit; text-align: left; }
    .row.static { cursor: default; }
    .ok { color: var(--success-color, #16a34a); } .dim { color: var(--secondary-text-color, #64748b); }
    .chart { width: 100%; height: 72px; display: block; margin-top: 6px; }
    .search { flex: 1; min-width: 140px; border-radius: 10px; border: 1px solid var(--divider-color, rgba(128,128,128,.22)); background: var(--secondary-background-color, #f1f5f9); color: inherit; padding: 8px 10px; }
    .pills, .tabs { display: flex; gap: 6px; flex-wrap: wrap; }
    .pill, .tab { border: 1px solid var(--divider-color, rgba(128,128,128,.24)); background: transparent; color: inherit; padding: 6px 12px; border-radius: 10px; font-weight: 600; }
    .pill.selected, .tab.active { background: var(--primary-color, #03a9f4); color: #fff; border-color: transparent; }
    .pill.danger { border-color: var(--error-color, #ef4444); color: var(--error-color, #ef4444); }
    .toggle { width: 46px; height: 26px; border-radius: 999px; border: 0; padding: 3px; background: var(--divider-color, rgba(128,128,128,.35)); }
    .toggle.on { background: var(--primary-color, #03a9f4); }
    .toggle .knob { display: block; width: 20px; height: 20px; border-radius: 50%; background: #fff; transition: transform .18s ease; }
    .toggle.on .knob { transform: translateX(20px); }
    .alerts { display: flex; flex-direction: column; gap: 8px; }
    .alert { display: flex; justify-content: space-between; gap: 12px; padding: 12px 16px; border-radius: 12px; border: 1px solid transparent; color: inherit; text-align: left; }
    .sev-warn { background: rgba(245,158,11,.13); border-color: rgba(245,158,11,.35); }
    .sev-error { background: rgba(239,68,68,.13); border-color: rgba(239,68,68,.35); }
    .modal { position: fixed; inset: 0; background: rgba(15,23,42,.45); display: grid; place-items: center; padding: 16px; z-index: 5; }
    .dialog { max-width: 420px; width: 100%; }
    .empty { text-align: center; padding: 36px 20px; }
    @media (max-width: 960px) { .kpi-grid, .grid { grid-template-columns: 1fr 1fr; } }
    @media (max-width: 720px) { .kpi-grid, .grid { grid-template-columns: 1fr; } .shell { padding: 14px 12px 32px; } .kpi-value { font-size: 20px; } }
    .narrow .kpi-grid, .narrow .grid { grid-template-columns: 1fr; }
  `;

  class FreeboxHomexaPanel extends HTMLElement {
    constructor() {
      super();
      this._hass = null;
      this._narrow = false;
      this._panel = null;
      this._entryId = "";
      this._query = "";
      this._filter = "all";
      this._confirm = "";
      this._confirmEntity = "";
      this._historyDown = [];
      this._historyUp = [];
      this._calls = [];
      this._callsError = false;
      this._historyKey = "";
      this._callsKey = "";
      this.attachShadow({ mode: "open" });
      this._styleEl = document.createElement("style");
      this._styleEl.textContent = PANEL_CSS;
      this._rootEl = document.createElement("div");
      this.shadowRoot.append(this._styleEl, this._rootEl);
      this._rootEl.addEventListener("click", (ev) => this._onClick(ev));
      this._rootEl.addEventListener("input", (ev) => this._onInput(ev));
    }

    set hass(value) {
      this._hass = value;
      this._render();
      this._refreshRemote();
    }

    set narrow(value) {
      this._narrow = Boolean(value);
      this._render();
    }

    set panel(value) {
      this._panel = value;
      this._render();
    }

    _title() {
      return (this._panel && (this._panel.title || (this._panel.config && this._panel.config.title))) || "Freebox Homexa";
    }

    _onInput(ev) {
      const input = ev.target;
      if (!input || input.dataset.search !== "1") return;
      this._query = input.value || "";
      this._render();
      const again = this._rootEl.querySelector("[data-search]");
      if (again) {
        again.focus();
        const end = again.value.length;
        again.setSelectionRange(end, end);
      }
    }

    _onClick(ev) {
      const btn = ev.target && ev.target.closest ? ev.target.closest("button") : null;
      if (!btn) return;
      if (btn.dataset.action === "menu") {
        this.dispatchEvent(new CustomEvent("hass-toggle-menu", { bubbles: true, composed: true }));
        return;
      }
      if (btn.dataset.entry) {
        this._entryId = btn.dataset.entry;
        this._historyKey = "";
        this._callsKey = "";
        this._render();
        this._refreshRemote();
        return;
      }
      if (btn.dataset.filter) {
        this._filter = btn.dataset.filter;
        this._render();
        return;
      }
      if (btn.dataset.more && this._hass) {
        this.dispatchEvent(new CustomEvent("hass-more-info", { bubbles: true, composed: true, detail: { entityId: btn.dataset.more } }));
        return;
      }
      if (btn.dataset.confirm) {
        this._confirm = btn.dataset.confirm;
        this._confirmEntity = btn.dataset.entity || "";
        this._render();
        return;
      }
      if (btn.dataset.action === "confirm-no") {
        this._confirm = "";
        this._render();
        return;
      }
      if (btn.dataset.action === "confirm-yes") {
        this._runConfirm();
        return;
      }
      if (!this._hass || !this._hass.callService) return;
      if (btn.dataset.action === "wifi" && btn.dataset.entity) {
        const st = stateOf(this._hass, btn.dataset.entity);
        if (st && st.state === "on") {
          this._confirm = "wifi";
          this._confirmEntity = btn.dataset.entity;
          this._render();
          return;
        }
        this._hass.callService("switch", "turn_on", { entity_id: btn.dataset.entity });
        return;
      }
      if (btn.dataset.press) {
        this._hass.callService("button", "press", { entity_id: btn.dataset.press });
        return;
      }
      if (btn.dataset.service && btn.dataset.svc && btn.dataset.entity) {
        this._hass.callService(btn.dataset.service, btn.dataset.svc, { entity_id: btn.dataset.entity });
      }
    }

    _runConfirm() {
      const kind = this._confirm;
      const entityId = this._confirmEntity;
      this._confirm = "";
      this._confirmEntity = "";
      this._render();
      if (!this._hass || !this._hass.callService) return;
      if (kind === "reboot" && entityId) this._hass.callService("button", "press", { entity_id: entityId });
      if (kind === "reload") this._hass.callService(DOMAIN, "reload", {});
      if (kind === "wifi" && entityId) this._hass.callService("switch", "turn_off", { entity_id: entityId });
    }

    async _refreshRemote() {
      if (!this._hass) return;
      const data = discoverPanelData(this._hass, this._entryId);
      if (!this._entryId && data.entries.length) this._entryId = data.entries[0];
      const historyKey = `${data.rateDown}|${data.rateUp}`;
      if (historyKey !== this._historyKey) {
        this._historyKey = historyKey;
        const down = await loadHistory(this._hass, data.rateDown);
        const up = await loadHistory(this._hass, data.rateUp);
        this._historyDown = down;
        this._historyUp = up;
        this._render();
      }
      const callState = stateOf(this._hass, data.calls);
      const callsKey = `${data.calls}|${callState ? callState.last_updated : ""}`;
      if (data.calls && callsKey !== this._callsKey) {
        this._callsKey = callsKey;
        const result = await loadCalls(this._hass, data.calls);
        this._calls = result.calls;
        this._callsError = result.error;
        this._render();
      }
    }

    _render() {
      if (!this._hass) return;
      const data = discoverPanelData(this._hass, this._entryId);
      if (!this._entryId && data.entries.length) this._entryId = data.entries[0];
      this._rootEl.innerHTML = renderPanelHtml(this._hass, data, {
        narrow: this._narrow,
        title: this._title(),
        query: this._query,
        filter: this._filter,
        entryId: this._entryId,
        historyDown: this._historyDown,
        historyUp: this._historyUp,
        calls: this._calls,
        callsError: this._callsError,
        confirm: this._confirm,
      });
    }
  }

  FreeboxHomexaPanel.discoverPanelData = discoverPanelData;
  FreeboxHomexaPanel.renderPanelHtml = renderPanelHtml;
  FreeboxHomexaPanel.t = t;
  FreeboxHomexaPanel.langOf = langOf;
  FreeboxHomexaPanel.loadHistory = loadHistory;
  FreeboxHomexaPanel.I18N = I18N;

  if (!customElements.get("freebox-homexa-panel")) {
    customElements.define("freebox-homexa-panel", FreeboxHomexaPanel);
  }
})();

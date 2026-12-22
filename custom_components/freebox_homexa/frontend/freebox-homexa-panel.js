/**
 * Panneau latéral « Freebox Homexa » pour Home Assistant.
 * Design adapted from XAV59213/chauffage (electric_heater panel).
 * Tableau de bord : états Home Assistant, historique via history/history_during_period,
 * journal d'appels via la commande existante freebox_homexa/calls. Aucun identifiant.
 * Thèmes clair et sombre (variables CSS HA), navigation, tuiles, mobile-first.
 */
(() => {
  const DOMAIN = "freebox_homexa";
  const LANGS = ["fr", "en", "de", "it", "nl"];
  const PAGES = ["overview", "box", "network", "devices", "wifi", "phone", "home", "tv"];
  // Same URLs as PLAYER_APP_BUTTONS in button.py: POST player/.../control/open.
  // play_media with these https URLs uses that same open path. No other app ids.
  const PLAYER_APPS = [
    { key: "youtube", name: "YouTube", url: "https://www.youtube.com", logo: "/freebox_homexa/youtube.png", bg: "#ff0000" },
    { key: "netflix", name: "Netflix", url: "https://www.netflix.com", logo: "/freebox_homexa/netflix.png", bg: "#111111" },
    { key: "disney", name: "Disney+", url: "https://www.disneyplus.com", bg: "#113ccf", text: "Disney+" },
    // Prime Video path from simple-icons 14.15.0 (CC0); later releases dropped the icon.
    { key: "prime", name: "Prime Video", url: "https://www.primevideo.com", bg: "#1f2e3e", fill: "#ffffff", path: "M0 9.508c0-.043.01-.073.028-.09.018-.017.047-.025.086-.025h.329c.07 0 .112.034.127.101l.032.119c.091-.088.202-.159.33-.21a1.04 1.04 0 0 1 .396-.079c.294 0 .528.109.7.326.171.217.257.51.257.88 0 .254-.042.475-.127.665-.086.19-.201.335-.347.437a.85.85 0 0 1-.502.154c-.125 0-.243-.02-.355-.06a.857.857 0 0 1-.288-.164v1.003c0 .043-.008.073-.025.09-.017.016-.046.025-.09.025H.115c-.04 0-.068-.009-.086-.025-.019-.017-.028-.047-.028-.09zm1.113.32a.868.868 0 0 0-.447.124v1.206a.834.834 0 0 0 .447.124c.17 0 .296-.058.376-.174.081-.117.121-.3.121-.55 0-.254-.04-.439-.118-.555-.08-.116-.206-.174-.379-.174zm2.248-.087c.121-.134.236-.23.344-.286a.733.733 0 0 1 .345-.085h.063c.043 0 .073.009.092.025.018.017.027.047.027.09v.385c0 .04-.008.068-.025.087-.017.018-.046.027-.089.027a.923.923 0 0 1-.082-.004 1.369 1.369 0 0 0-.383.025c-.1.02-.186.045-.256.076v1.54c0 .04-.008.069-.025.087-.016.018-.046.028-.089.028h-.437c-.04 0-.069-.01-.087-.028-.018-.018-.028-.047-.028-.087V9.508c0-.043.01-.073.028-.09.018-.017.047-.025.087-.025h.328c.07 0 .112.034.128.1zm1.526-.71a.396.396 0 0 1-.278-.096.338.338 0 0 1-.105-.262c0-.11.035-.197.105-.26a.395.395 0 0 1 .278-.097c.116 0 .208.032.278.096.07.064.105.151.105.261a.34.34 0 0 1-.105.262.396.396 0 0 1-.278.096zm-.333.477c0-.043.01-.073.027-.09.019-.017.048-.025.087-.025h.438c.043 0 .072.008.089.025s.025.047.025.09v2.113c0 .04-.008.069-.025.087-.017.018-.046.028-.09.028h-.437c-.04 0-.068-.01-.087-.028-.018-.018-.027-.047-.027-.087zm1.837.11c.161-.107.306-.183.435-.227.13-.045.263-.067.4-.067.273 0 .466.098.579.294.155-.104.3-.18.438-.225.137-.046.278-.069.424-.069.213 0 .377.06.495.179.117.12.175.286.175.5v1.618c0 .04-.008.069-.025.087-.017.019-.046.027-.089.027h-.438c-.04 0-.068-.008-.086-.027-.018-.018-.028-.047-.028-.087V10.15c0-.208-.092-.312-.278-.312-.164 0-.33.04-.497.119v1.664c0 .04-.008.069-.025.087-.017.019-.046.027-.09.027h-.437c-.04 0-.068-.008-.086-.027-.019-.018-.028-.047-.028-.087V10.15c0-.208-.093-.312-.278-.312-.17 0-.337.04-.502.123v1.66c0 .04-.008.069-.025.087-.017.019-.046.027-.089.027h-.438c-.039 0-.068-.008-.086-.027-.018-.018-.027-.047-.027-.087V9.508c0-.043.009-.073.027-.09.018-.017.047-.025.086-.025h.329c.07 0 .112.034.128.101zm4.387 1.16a1.81 1.81 0 0 1-.451-.05c.018.204.08.35.185.44.105.088.263.132.476.132.085 0 .168-.005.249-.016a3.08 3.08 0 0 0 .362-.078.143.143 0 0 1 .023-.002c.052 0 .078.035.078.105v.211c0 .049-.007.083-.02.103a.169.169 0 0 1-.08.053 1.953 1.953 0 0 1-.708.128c-.377 0-.666-.103-.868-.312-.203-.207-.304-.505-.304-.893 0-.398.104-.71.31-.935.207-.227.494-.34.862-.34.283 0 .504.069.664.206a.69.69 0 0 1 .24.55c0 .23-.087.403-.258.52-.172.119-.425.177-.76.177zm.064-.99c-.292 0-.46.18-.506.54.122.025.257.037.406.037.155 0 .267-.024.337-.071.07-.047.105-.12.105-.218 0-.193-.114-.289-.342-.289zm2.948 1.946a.21.21 0 0 1-.075-.011.119.119 0 0 1-.05-.037.274.274 0 0 1-.038-.071l-.777-2.04a1.863 1.863 0 0 1-.023-.063.162.162 0 0 1-.009-.05c0-.047.03-.07.091-.07h.454c.049 0 .084.01.107.028.023.018.04.049.052.092l.468 1.622.477-1.622a.175.175 0 0 1 .052-.092c.023-.018.058-.027.107-.027h.44c.061 0 .091.022.091.068a.16.16 0 0 1-.009.05l-.022.065-.777 2.039a.274.274 0 0 1-.039.07.122.122 0 0 1-.047.038.207.207 0 0 1-.078.01zm2.02-2.703a.393.393 0 0 1-.277-.097.338.338 0 0 1-.105-.26c0-.11.035-.198.105-.262a.393.393 0 0 1 .277-.096c.115 0 .207.032.277.096.07.064.104.151.104.261 0 .11-.034.197-.104.261a.393.393 0 0 1-.277.097zm-.218 2.703c-.04 0-.068-.01-.086-.028-.019-.018-.028-.047-.028-.087V9.507c0-.043.01-.072.028-.09.018-.016.047-.024.086-.024h.436c.042 0 .072.008.089.025.016.017.024.046.024.09v2.111c0 .04-.008.07-.024.087-.017.019-.047.028-.09.028zm1.948.05a.869.869 0 0 1-.513-.153.97.97 0 0 1-.334-.426 1.6 1.6 0 0 1-.116-.63c0-.38.09-.682.268-.91a.856.856 0 0 1 .709-.341.98.98 0 0 1 .622.206V8.458c0-.043.01-.073.027-.09.018-.016.047-.025.087-.025h.436c.042 0 .071.009.088.025.017.017.025.047.025.09v3.161c0 .04-.008.07-.025.087-.017.019-.046.028-.088.028h-.364a.135.135 0 0 1-.084-.023.137.137 0 0 1-.043-.078l-.027-.105a.958.958 0 0 1-.668.256zm.218-.504a.762.762 0 0 0 .418-.128v-1.21a.872.872 0 0 0-.45-.114c-.16 0-.28.06-.358.18-.08.121-.118.304-.118.548 0 .245.041.426.124.546.084.119.212.178.384.178zm2.588-.51c-.169 0-.315-.016-.44-.05.018.201.078.345.18.432.103.087.257.13.465.13.083 0 .164-.005.242-.016a2.997 2.997 0 0 0 .354-.076.135.135 0 0 1 .022-.002c.05 0 .075.035.075.103v.207c0 .048-.007.082-.02.101a.165.165 0 0 1-.077.052 1.895 1.895 0 0 1-.69.126c-.367 0-.65-.102-.846-.306-.197-.204-.296-.496-.296-.876 0-.39.1-.695.302-.917.202-.222.482-.333.84-.333.276 0 .492.068.647.203a.678.678 0 0 1 .234.539c0 .225-.084.395-.251.51-.168.115-.415.173-.74.173zm.063-.97c-.285 0-.45.176-.494.53.119.024.25.036.396.036.15 0 .26-.024.329-.07.068-.046.102-.117.102-.213 0-.19-.111-.284-.333-.284zm2.442 2.003c-.36 0-.642-.11-.845-.328-.203-.218-.304-.523-.304-.914 0-.388.101-.691.304-.91.203-.218.485-.327.845-.327s.642.109.845.327c.203.219.304.522.304.91 0 .39-.101.696-.304.914-.203.218-.485.328-.845.328zm0-.514c.318 0 .477-.242.477-.728 0-.483-.16-.724-.477-.724-.318 0-.477.241-.477.724 0 .486.16.728.477.728zm-6.844 1.886c.405-.306.944-.408 1.39-.408.418 0 .756.09.828.185.15.2-.039 1.584-.775 2.244-.112.102-.22.047-.17-.087.166-.442.536-1.436.36-1.677-.175-.242-1.158-.115-1.6-.058-.068.008-.107-.02-.112-.061v-.023c.004-.036.03-.078.079-.115zm-10.184-.172a.105.105 0 0 1 .106-.091c.027 0 .057.009.089.028a11.778 11.778 0 0 0 6.194 1.772c1.52 0 3.19-.34 4.726-1.043.232-.105.426.164.2.346-1.371 1.09-3.359 1.67-5.07 1.67-2.397 0-4.557-.956-6.191-2.547a.173.173 0 0 1-.054-.097Z" },
    { key: "browser", nameKey: "appBrowser", url: "https://www.google.com", bg: "var(--secondary-background-color,#eef2f6)", icon: "mdi:web" },
    { key: "canal", name: "Canal+", url: "https://www.canalplus.com", bg: "#111111", text: "Canal+" },
    // HBO Max slug is the Max streaming mark. The simple-icons "max" slug is Cycling '74, unused here.
    { key: "max", name: "Max", url: "https://play.max.com", bg: "#f4f4f5", fill: "#000000", path: "M3.784 8.716c-.655 0-1.32.29-2.173.946v-.78H0v6.236h1.715V11.24c.749-.592 1.091-.78 1.372-.78.333 0 .551.209.551.729v3.928h1.715V11.23c.748-.582 1.081-.769 1.372-.769.333 0 .55.208.55.728v3.928H8.99v-4.53c0-1.403-.8-1.871-1.57-1.871-.654 0-1.32.27-2.192.936-.28-.697-.894-.936-1.444-.936zm8.689 0c-1.705 0-3.118 1.466-3.118 3.284 0 1.82 1.413 3.285 3.118 3.285.842 0 1.57-.312 2.131-.988v.82h1.632V8.883h-1.632v.822c-.561-.676-1.29-.988-2.131-.988zm4.064.166c.707 1.102 1.507 2.09 2.443 3.077a26.593 26.593 0 0 0-2.443 3.16h2.069a13.603 13.603 0 0 1 1.673-2.183 14.067 14.067 0 0 1 1.632 2.182H24a25.142 25.142 0 0 0-2.432-3.16A23.918 23.918 0 0 0 24 8.883h-2.047a14.65 14.65 0 0 1-1.674 2.11 13.357 13.357 0 0 1-1.674-2.11zm-3.804 1.279c1.018 0 1.84.82 1.84 1.84a1.837 1.837 0 0 1-1.84 1.839c-1.019 0-1.84-.82-1.84-1.84 0-1.018.821-1.84 1.84-1.84zm0 .415c-.78 0-1.414.633-1.414 1.423s.634 1.424 1.413 1.424c.78 0 1.414-.634 1.414-1.424s-.634-1.424-1.414-1.424z" },
    { key: "appletv", name: "Apple TV", url: "https://tv.apple.com", bg: "#f4f4f5", fill: "#000000", path: "M20.57 17.735h-1.815l-3.34-9.203h1.633l2.02 5.987c.075.231.273.9.586 2.012l.297-.997.33-1.006 2.094-6.004H24zm-5.344-.066a5.76 5.76 0 0 1-1.55.207c-1.23 0-1.84-.693-1.84-2.087V9.646h-1.063V8.532h1.121V7.081l1.476-.602v2.062h1.707v1.113H13.38v5.805c0 .446.074.75.214.932.14.182.396.264.75.264.207 0 .495-.041.883-.115zm-7.29-5.343c.017 1.764 1.55 2.358 1.567 2.366-.017.042-.248.842-.808 1.658-.487.71-.99 1.418-1.79 1.435-.783.016-1.03-.462-1.93-.462-.89 0-1.17.445-1.913.478-.758.025-1.344-.775-1.838-1.484-.998-1.451-1.765-4.098-.734-5.88.51-.89 1.426-1.451 2.416-1.46.75-.016 1.468.512 1.93.512.461 0 1.327-.627 2.234-.536.38.016 1.452.157 2.136 1.154-.058.033-1.278.743-1.27 2.219M6.468 7.988c.404-.495.685-1.18.61-1.864-.585.025-1.294.388-1.723.883-.38.437-.71 1.138-.619 1.806.652.05 1.328-.338 1.732-.825Z" },
  ];
  const PLAYER_APP_URLS = new Set(PLAYER_APPS.map((app) => app.url));

  const I18N = {
    en: {
      subtitle: "Freebox dashboard", connection: "Connection", connected: "Connected", disconnected: "Unreachable",
      download: "Download", upload: "Upload", devicesOnline: "Devices online", missed: "Missed calls",
      alarm: "Alarm", wifi: "Wi-Fi", wifiOn: "Wi-Fi on", wifiOff: "Wi-Fi off",
      overview: "Overview", network: "Network", devices: "Devices", phone: "Phone", home: "Home", tv: "TV",
      server: "Freebox Server", bandwidth: "Bandwidth, last hour", historyEmpty: "History appears once samples exist.",
      ipv4: "External IP", uptime: "Uptime", temperatures: "Temperatures", fans: "Fans", disks: "Disks",
      networks: "Networks", clients: "Clients", search: "Search a device", showOffline: "Show offline",
      hideOffline: "Hide offline", online: "Online", offline: "Offline", noDevice: "No device matches.",
      recentCalls: "Recent calls", voicemail: "Voicemail", unread: "Unread", noCalls: "No recent call.",
      noVoicemail: "No voicemail.", callsUnavailable: "Call log unavailable.", hiddenNumber: "Number hidden",
      incoming: "Incoming", outgoing: "Outgoing", missedCall: "Missed", today: "Today", yesterday: "Yesterday",
      play: "Play", player: "Player", noPlayer: "No Player detected.", noHome: "No Home device.",
      repeaters: "Repeaters", noRepeater: "No repeater.", pvr: "TV recordings", noPvr: "No scheduled recording.",
      actions: "Actions", groupFreebox: "Freebox", groupWifi: "Wi-Fi", groupPhone: "Phone",
      reboot: "Restart", reload: "Reload", wifiToggle: "Wi-Fi", markRead: "Mark read",
      ringFxs: "Ring FXS", stopFxs: "Stop FXS", confirmTitle: "Confirm this action",
      confirmReboot: "Restart the Freebox? The network will drop for a few minutes.",
      confirmReload: "Reload Freebox Homexa? Entities will be unavailable briefly.",
      confirmWifiOff: "Turn Wi-Fi off? Wireless clients will disconnect.",
      confirm: "Confirm", cancel: "Cancel", entry: "Freebox", empty: "No Freebox Homexa entity yet.",
      emptyHint: "Add the integration, then enable this panel in its options.", menu: "Menu", live: "Live",
      loading: "Loading", open: "Open", close: "Close", stop: "Stop", closed: "Closed", stateOpen: "Open",
      unavailable: "Unavailable", alerts: "Alerts", noAlerts: "No active alert", signal: "Signal",
      armed_home: "Home", armed_away: "Away", disarmed: "Disarmed", triggered: "Triggered",
      playing: "Playing", paused: "Paused", idle: "Idle", off: "Off", standby: "Standby", on: "On", streaming: "Streaming",
      detectors: "Detectors", shutters: "Shutters", cameras: "Cameras", remote: "Remote",
      mute: "Mute", unmute: "Unmute", volume: "Volume", selectPlayer: "Player", tntMissing: "TV guide unavailable.",
      keyHome: "Home", keyBack: "Back", keyOk: "OK", keyUp: "Up", keyDown: "Down", keyLeft: "Left", keyRight: "Right", keyPower: "Power",
      powerOn: "Turn off", powerOff: "Turn on", powerUnsupported: "Power control unavailable",
      keyChUp: "Channel +", keyChDown: "Channel -", keyVolUp: "Volume +", keyVolDown: "Volume -", keyMute: "Mute", keyPrev: "Previous", keyPlay: "Play / pause", keyNext: "Next",
      box: "My Freebox", navBox: "My box", navOverview: "Home", navNetwork: "Net", navDevices: "Devices", navWifi: "Wi-Fi", navPhone: "Phone", navHome: "House", navTv: "TV",
      statusNormal: "Normal", statusAnomaly: "Anomaly", fanCallout: "Fan", cpuCallout: "CPU", wifiCallout: "Wi-Fi", ethCallout: "Ethernet", mediaCallout: "Fibre / xDSL", systemCallout: "System",
      portsUp: "connected", history24: "Last 24 hours", tileInternet: "Internet", tileTemps: "Temperatures", tileFans: "Cooling", tileNetwork: "Network", tileSystem: "System",
      knownDevices: "known devices", familyDelta: "Freebox Delta", familyRevolution: "Freebox Revolution", familyMini: "Freebox Mini 4K", familyOne: "Freebox One",
      familyPop: "Freebox Pop", familyPopS: "Freebox Pop S", familyUltra: "Freebox Ultra", familyUltraEssentiel: "Freebox Ultra Essentiel", familyGeneric: "Freebox Server",
      noteV7: "Freebox Server v7 · Player Devialet", noteV6: "Freebox Server v6", noteMini: "Freebox Server Mini 4K", noteOne: "Freebox Server One", noteV8: "Freebox Server v8", noteV9: "Freebox Server v9",
      mediaFtth: "Fibre", mediaXdsl: "xDSL", mediaBackup: "4G backup", exploded: "Exploded view",
      heroServer: "Server", heroPlayer: "Player Devialet", playerState: "Player", playerVolume: "Volume",
      nowPlaying: "Now playing", noArtwork: "No broadcast image", playerIdle: "Nothing playing", appBrowser: "Browser",
      sortName: "Name", sortLink: "Connection", sortSeen: "Last seen", filterAll: "All", filter24: "Wi-Fi 2.4", filter5: "Wi-Fi 5", filterEth: "Ethernet", filterRep: "Repeater",
      dect: "DECT", dectRing: "Ring handsets", dectStop: "Stop ring", batteries: "Batteries", lanPorts: "LAN ports", alertsTitle: "Alerts",
      lastSeen: "Last seen", signal: "Signal", vendor: "Vendor", mac: "MAC", closeSheet: "Close", moreInfo: "Details",
      wifiStateOn: "Wi-Fi on", wifiStateOff: "Wi-Fi off", lowBattery: "Low battery", diskLow: "Disk almost full",
      handset: "Handset", onHook: "On hook", offHook: "Off hook", hookUnknown: "Hook unknown", ringing: "Ringing",
      listenPhone: "On my phone", listenPlayer: "On the Player", markVmRead: "Read", deleteVm: "Delete", phoneActions: "Phone",
      chipOnline: "Online", chipOffline: "Disconnected", voicemailUnread: "Unread voicemail",
      ethernet: "Ethernet", repeaterLink: "Repeater", legendDown: "Download", legendUp: "Upload",
      hourAgo: "-60 min", halfHour: "-30 min", now: "Now", shuttersClosedOne: "closed", shuttersClosedMany: "closed", detectorsAlertOne: "open", detectorsAlertMany: "open",
    },
    fr: {
      subtitle: "Tableau de bord Freebox", connection: "Connexion", connected: "Connectée", disconnected: "Injoignable",
      download: "Téléchargement", upload: "Envoi", devicesOnline: "Appareils en ligne", missed: "Appels manqués",
      alarm: "Alarme", wifi: "Wi-Fi", wifiOn: "Wi-Fi activé", wifiOff: "Wi-Fi désactivé",
      overview: "Vue d'ensemble", network: "Réseau", devices: "Appareils", phone: "Téléphone", home: "Maison", tv: "TV",
      server: "Freebox Server", bandwidth: "Débits, dernière heure", historyEmpty: "L'historique apparaîtra dès les premiers points.",
      ipv4: "IP externe", uptime: "Durée de fonctionnement", temperatures: "Températures", fans: "Ventilateurs", disks: "Disques",
      networks: "Réseaux", clients: "Clients", search: "Rechercher un appareil", showOffline: "Afficher hors ligne",
      hideOffline: "Masquer hors ligne", online: "En ligne", offline: "Hors ligne", noDevice: "Aucun appareil.",
      recentCalls: "Derniers appels", voicemail: "Messagerie", unread: "Non lu", noCalls: "Aucun appel récent.",
      noVoicemail: "Aucun message vocal.", callsUnavailable: "Journal d'appels indisponible.", hiddenNumber: "Numéro masqué",
      incoming: "Entrant", outgoing: "Sortant", missedCall: "Manqué", today: "Aujourd'hui", yesterday: "Hier",
      play: "Écouter", player: "Player", noPlayer: "Aucun Player détecté.", noHome: "Aucun appareil Home.",
      repeaters: "Répéteurs", noRepeater: "Aucun répéteur.", pvr: "Enregistrements TV", noPvr: "Aucun enregistrement programmé.",
      actions: "Actions", groupFreebox: "Freebox", groupWifi: "Wi-Fi", groupPhone: "Téléphone",
      reboot: "Redémarrer", reload: "Recharger", wifiToggle: "Wi-Fi", markRead: "Marquer lus",
      ringFxs: "Sonner FXS", stopFxs: "Arrêter FXS", confirmTitle: "Confirmer cette action",
      confirmReboot: "Redémarrer la Freebox ? Le réseau sera coupé quelques minutes.",
      confirmReload: "Recharger Freebox Homexa ? Les entités seront brièvement indisponibles.",
      confirmWifiOff: "Couper le Wi-Fi ? Les clients sans fil seront déconnectés.",
      confirm: "Confirmer", cancel: "Annuler", entry: "Freebox", empty: "Aucune entité Freebox Homexa.",
      emptyHint: "Ajoutez l'intégration, puis activez ce panneau dans ses options.", menu: "Menu", live: "Direct",
      loading: "Chargement", open: "Ouvrir", close: "Fermer", stop: "Stop", closed: "Fermé", stateOpen: "Ouvert",
      unavailable: "Indisponible", alerts: "Alertes", noAlerts: "Aucune alerte active", signal: "Signal",
      armed_home: "Présent", armed_away: "Absent", disarmed: "Désarmé", triggered: "Déclenchée",
      playing: "Lecture", paused: "Pause", idle: "Inactif", off: "Éteint", standby: "Veille", on: "Allumé", streaming: "Diffusion",
      detectors: "Détecteurs", shutters: "Volets", cameras: "Caméras", remote: "Télécommande",
      mute: "Muet", unmute: "Rétablir", volume: "Volume", selectPlayer: "Player", tntMissing: "Guide TV indisponible.",
      keyHome: "Accueil", keyBack: "Retour", keyOk: "OK", keyUp: "Haut", keyDown: "Bas", keyLeft: "Gauche", keyRight: "Droite", keyPower: "Marche/Arrêt",
      powerOn: "Éteindre", powerOff: "Allumer", powerUnsupported: "Commande d'alimentation indisponible",
      keyChUp: "Chaîne +", keyChDown: "Chaîne -", keyVolUp: "Volume +", keyVolDown: "Volume -", keyMute: "Muet", keyPrev: "Précédent", keyPlay: "Lecture / pause", keyNext: "Suivant",
      box: "Ma Freebox", navBox: "Ma box", navOverview: "Accueil", navNetwork: "Réseau", navDevices: "Apps", navWifi: "Wi-Fi", navPhone: "Tél.", navHome: "Maison", navTv: "TV",
      statusNormal: "Normal", statusAnomaly: "Anomalie", fanCallout: "Ventilateur", cpuCallout: "CPU", wifiCallout: "Wi-Fi", ethCallout: "Ethernet", mediaCallout: "Fibre / xDSL", systemCallout: "Système",
      portsUp: "connectés", history24: "Dernières 24 h", tileInternet: "Internet", tileTemps: "Températures", tileFans: "Ventilation", tileNetwork: "Réseau", tileSystem: "Système",
      knownDevices: "appareils connus", familyDelta: "Freebox Delta", familyRevolution: "Freebox Révolution", familyMini: "Freebox Mini 4K", familyOne: "Freebox One",
      familyPop: "Freebox Pop", familyPopS: "Freebox Pop S", familyUltra: "Freebox Ultra", familyUltraEssentiel: "Freebox Ultra Essentiel", familyGeneric: "Freebox Server",
      noteV7: "Freebox Server v7 · Player Devialet", noteV6: "Freebox Server v6", noteMini: "Freebox Server Mini 4K", noteOne: "Freebox Server One", noteV8: "Freebox Server v8", noteV9: "Freebox Server v9",
      mediaFtth: "Fibre", mediaXdsl: "xDSL", mediaBackup: "Secours 4G", exploded: "Vue éclatée",
      heroServer: "Server", heroPlayer: "Player Devialet", playerState: "Player", playerVolume: "Volume",
      nowPlaying: "En cours", noArtwork: "Aucune image de diffusion", playerIdle: "Aucune diffusion", appBrowser: "Navigateur",
      sortName: "Nom", sortLink: "Connexion", sortSeen: "Vu récemment", filterAll: "Tous", filter24: "Wi-Fi 2.4", filter5: "Wi-Fi 5", filterEth: "Ethernet", filterRep: "Répéteur",
      dect: "DECT", dectRing: "Sonner les combinés", dectStop: "Arrêter", batteries: "Piles", lanPorts: "Ports LAN", alertsTitle: "Alertes",
      lastSeen: "Vu", signal: "Signal", vendor: "Fabricant", mac: "MAC", closeSheet: "Fermer", moreInfo: "Détails",
      wifiStateOn: "Wi-Fi activé", wifiStateOff: "Wi-Fi désactivé", lowBattery: "Pile faible", diskLow: "Disque presque plein",
      handset: "Combiné", onHook: "Raccroché", offHook: "Décroché", hookUnknown: "État inconnu", ringing: "Sonne",
      listenPhone: "Sur mon téléphone", listenPlayer: "Sur le Player", markVmRead: "Lu", deleteVm: "Supprimer", phoneActions: "Téléphone",
      chipOnline: "En ligne", chipOffline: "Déconnecté", voicemailUnread: "Messagerie non lue",
      ethernet: "Ethernet", repeaterLink: "Répéteur", legendDown: "Descendant", legendUp: "Montant",
      hourAgo: "-60 min", halfHour: "-30 min", now: "Maintenant", shuttersClosedOne: "fermé", shuttersClosedMany: "fermés", detectorsAlertOne: "ouvert", detectorsAlertMany: "ouverts",
    },
    de: {
      subtitle: "Freebox-Übersicht", connection: "Verbindung", connected: "Verbunden", disconnected: "Nicht erreichbar",
      download: "Download", upload: "Upload", devicesOnline: "Geräte online", missed: "Verpasste Anrufe",
      alarm: "Alarm", wifi: "WLAN", wifiOn: "WLAN ein", wifiOff: "WLAN aus",
      overview: "Übersicht", network: "Netz", devices: "Geräte", phone: "Telefon", home: "Haus", tv: "TV",
      server: "Freebox Server", bandwidth: "Datenrate, letzte Stunde", historyEmpty: "Der Verlauf erscheint mit den ersten Werten.",
      ipv4: "Externe IP", uptime: "Laufzeit", temperatures: "Temperaturen", fans: "Lüfter", disks: "Datenträger",
      networks: "Netze", clients: "Clients", search: "Gerät suchen", showOffline: "Offline anzeigen",
      hideOffline: "Offline ausblenden", online: "Online", offline: "Offline", noDevice: "Kein Gerät.",
      recentCalls: "Letzte Anrufe", voicemail: "Sprachnachrichten", unread: "Ungelesen", noCalls: "Kein aktueller Anruf.",
      noVoicemail: "Keine Sprachnachricht.", callsUnavailable: "Anrufliste nicht verfügbar.", hiddenNumber: "Nummer ausgeblendet",
      incoming: "Eingehend", outgoing: "Ausgehend", missedCall: "Verpasst", today: "Heute", yesterday: "Gestern",
      play: "Abspielen", player: "Player", noPlayer: "Kein Player erkannt.", noHome: "Kein Home-Gerät.",
      repeaters: "Repeater", noRepeater: "Kein Repeater.", pvr: "TV-Aufnahmen", noPvr: "Keine geplante Aufnahme.",
      actions: "Aktionen", groupFreebox: "Freebox", groupWifi: "WLAN", groupPhone: "Telefon",
      reboot: "Neustart", reload: "Neu laden", wifiToggle: "WLAN", markRead: "Gelesen",
      ringFxs: "FXS klingeln", stopFxs: "FXS stoppen", confirmTitle: "Diese Aktion bestätigen",
      confirmReboot: "Freebox neu starten? Das Netz fällt einige Minuten aus.",
      confirmReload: "Freebox Homexa neu laden? Entitäten sind kurz nicht verfügbar.",
      confirmWifiOff: "WLAN ausschalten? Drahtlose Clients werden getrennt.",
      confirm: "Bestätigen", cancel: "Abbrechen", entry: "Freebox", empty: "Noch keine Freebox-Homexa-Entität.",
      emptyHint: "Integration hinzufügen und dieses Panel in den Optionen aktivieren.", menu: "Menü", live: "Live",
      loading: "Laden", open: "Öffnen", close: "Schließen", stop: "Stopp", closed: "Geschlossen", stateOpen: "Offen",
      unavailable: "Nicht verfügbar", alerts: "Warnungen", noAlerts: "Keine aktive Warnung", signal: "Signal",
      armed_home: "Zuhause", armed_away: "Abwesend", disarmed: "Unscharf", triggered: "Ausgelöst",
      playing: "Wiedergabe", paused: "Pause", idle: "Bereit", off: "Aus", standby: "Standby", on: "Ein", streaming: "Übertragung",
      detectors: "Melder", shutters: "Rollläden", cameras: "Kameras", remote: "Fernbedienung",
      mute: "Stumm", unmute: "Ton an", volume: "Lautstärke", selectPlayer: "Player", tntMissing: "TV-Guide nicht verfügbar.",
      keyHome: "Start", keyBack: "Zurück", keyOk: "OK", keyUp: "Hoch", keyDown: "Runter", keyLeft: "Links", keyRight: "Rechts", keyPower: "Ein/Aus",
      powerOn: "Ausschalten", powerOff: "Einschalten", powerUnsupported: "Ein/Aus nicht verfügbar",
      keyChUp: "Sender +", keyChDown: "Sender -", keyVolUp: "Lautstärke +", keyVolDown: "Lautstärke -", keyMute: "Stumm", keyPrev: "Zurück", keyPlay: "Wiedergabe / Pause", keyNext: "Weiter",
      box: "Meine Freebox", navBox: "Meine Box", navOverview: "Start", navNetwork: "Netz", navDevices: "Geräte", navWifi: "WLAN", navPhone: "Tel.", navHome: "Haus", navTv: "TV",
      statusNormal: "Normal", statusAnomaly: "Anomalie", fanCallout: "Lüfter", cpuCallout: "CPU", wifiCallout: "WLAN", ethCallout: "Ethernet", mediaCallout: "Glasfaser / xDSL", systemCallout: "System",
      portsUp: "verbunden", history24: "Letzte 24 Std.", tileInternet: "Internet", tileTemps: "Temperaturen", tileFans: "Kühlung", tileNetwork: "Netz", tileSystem: "System",
      knownDevices: "bekannte Geräte", familyDelta: "Freebox Delta", familyRevolution: "Freebox Revolution", familyMini: "Freebox Mini 4K", familyOne: "Freebox One",
      familyPop: "Freebox Pop", familyPopS: "Freebox Pop S", familyUltra: "Freebox Ultra", familyUltraEssentiel: "Freebox Ultra Essentiel", familyGeneric: "Freebox Server",
      noteV7: "Freebox Server v7 · Player Devialet", noteV6: "Freebox Server v6", noteMini: "Freebox Server Mini 4K", noteOne: "Freebox Server One", noteV8: "Freebox Server v8", noteV9: "Freebox Server v9",
      mediaFtth: "Glasfaser", mediaXdsl: "xDSL", mediaBackup: "4G-Backup", exploded: "Explosionsansicht",
      heroServer: "Server", heroPlayer: "Player Devialet", playerState: "Player", playerVolume: "Lautstärke",
      nowPlaying: "Aktuell", noArtwork: "Kein Sendebild", playerIdle: "Keine Wiedergabe", appBrowser: "Browser",
      sortName: "Name", sortLink: "Verbindung", sortSeen: "Zuletzt", filterAll: "Alle", filter24: "WLAN 2.4", filter5: "WLAN 5", filterEth: "Ethernet", filterRep: "Repeater",
      dect: "DECT", dectRing: "Mobilteile rufen", dectStop: "Stopp", batteries: "Batterien", lanPorts: "LAN-Ports", alertsTitle: "Warnungen",
      lastSeen: "Zuletzt", signal: "Signal", vendor: "Hersteller", mac: "MAC", closeSheet: "Schließen", moreInfo: "Details",
      wifiStateOn: "WLAN ein", wifiStateOff: "WLAN aus", lowBattery: "Batterie schwach", diskLow: "Datenträger fast voll",
      handset: "Mobilteil", onHook: "Aufgelegt", offHook: "Abgenommen", hookUnknown: "Status unbekannt", ringing: "Klingelt",
      listenPhone: "Auf meinem Telefon", listenPlayer: "Auf dem Player", markVmRead: "Gelesen", deleteVm: "Löschen", phoneActions: "Telefon",
      chipOnline: "Online", chipOffline: "Getrennt", voicemailUnread: "Ungelesene Sprachnachrichten",
      ethernet: "Ethernet", repeaterLink: "Repeater", legendDown: "Download", legendUp: "Upload",
      hourAgo: "-60 Min", halfHour: "-30 Min", now: "Jetzt", shuttersClosedOne: "geschlossen", shuttersClosedMany: "geschlossen", detectorsAlertOne: "offen", detectorsAlertMany: "offen",
    },
    it: {
      subtitle: "Cruscotto Freebox", connection: "Connessione", connected: "Connessa", disconnected: "Non raggiungibile",
      download: "Download", upload: "Upload", devicesOnline: "Dispositivi online", missed: "Chiamate perse",
      alarm: "Allarme", wifi: "Wi-Fi", wifiOn: "Wi-Fi attivo", wifiOff: "Wi-Fi spento",
      overview: "Panoramica", network: "Rete", devices: "Dispositivi", phone: "Telefono", home: "Casa", tv: "TV",
      server: "Freebox Server", bandwidth: "Banda, ultima ora", historyEmpty: "La cronologia apparirà con i primi punti.",
      ipv4: "IP esterno", uptime: "Tempo di attività", temperatures: "Temperature", fans: "Ventole", disks: "Dischi",
      networks: "Reti", clients: "Client", search: "Cerca un dispositivo", showOffline: "Mostra offline",
      hideOffline: "Nascondi offline", online: "Online", offline: "Offline", noDevice: "Nessun dispositivo.",
      recentCalls: "Chiamate recenti", voicemail: "Segreteria", unread: "Non letto", noCalls: "Nessuna chiamata recente.",
      noVoicemail: "Nessun messaggio vocale.", callsUnavailable: "Registro chiamate non disponibile.", hiddenNumber: "Numero nascosto",
      incoming: "In entrata", outgoing: "In uscita", missedCall: "Persa", today: "Oggi", yesterday: "Ieri",
      play: "Ascolta", player: "Player", noPlayer: "Nessun Player rilevato.", noHome: "Nessun dispositivo Home.",
      repeaters: "Ripetitori", noRepeater: "Nessun ripetitore.", pvr: "Registrazioni TV", noPvr: "Nessuna registrazione programmata.",
      actions: "Azioni", groupFreebox: "Freebox", groupWifi: "Wi-Fi", groupPhone: "Telefono",
      reboot: "Riavvia", reload: "Ricarica", wifiToggle: "Wi-Fi", markRead: "Segna lette",
      ringFxs: "Squilla FXS", stopFxs: "Ferma FXS", confirmTitle: "Conferma questa azione",
      confirmReboot: "Riavviare la Freebox? La rete resterà assente per alcuni minuti.",
      confirmReload: "Ricaricare Freebox Homexa? Le entità saranno brevemente non disponibili.",
      confirmWifiOff: "Spegnere il Wi-Fi? I client wireless verranno disconnessi.",
      confirm: "Conferma", cancel: "Annulla", entry: "Freebox", empty: "Nessuna entità Freebox Homexa.",
      emptyHint: "Aggiungi l'integrazione, poi attiva questo pannello nelle opzioni.", menu: "Menu", live: "Live",
      loading: "Caricamento", open: "Apri", close: "Chiudi", stop: "Stop", closed: "Chiuso", stateOpen: "Aperto",
      unavailable: "Non disponibile", alerts: "Avvisi", noAlerts: "Nessun avviso attivo", signal: "Segnale",
      armed_home: "Casa", armed_away: "Fuori", disarmed: "Disarmato", triggered: "Attivato",
      playing: "Riproduzione", paused: "Pausa", idle: "Inattivo", off: "Spento", standby: "Standby", on: "Acceso", streaming: "Streaming",
      detectors: "Rilevatori", shutters: "Tapparelle", cameras: "Telecamere", remote: "Telecomando",
      mute: "Muto", unmute: "Riattiva", volume: "Volume", selectPlayer: "Player", tntMissing: "Guida TV non disponibile.",
      keyHome: "Home", keyBack: "Indietro", keyOk: "OK", keyUp: "Su", keyDown: "Giù", keyLeft: "Sinistra", keyRight: "Destra", keyPower: "Accensione",
      powerOn: "Spegni", powerOff: "Accendi", powerUnsupported: "Comando di accensione non disponibile",
      keyChUp: "Canale +", keyChDown: "Canale -", keyVolUp: "Volume +", keyVolDown: "Volume -", keyMute: "Muto", keyPrev: "Precedente", keyPlay: "Play / pausa", keyNext: "Successivo",
      box: "La mia Freebox", navBox: "La mia box", navOverview: "Home", navNetwork: "Rete", navDevices: "Disp.", navWifi: "Wi-Fi", navPhone: "Tel.", navHome: "Casa", navTv: "TV",
      statusNormal: "Normale", statusAnomaly: "Anomalia", fanCallout: "Ventola", cpuCallout: "CPU", wifiCallout: "Wi-Fi", ethCallout: "Ethernet", mediaCallout: "Fibra / xDSL", systemCallout: "Sistema",
      portsUp: "collegate", history24: "Ultime 24 h", tileInternet: "Internet", tileTemps: "Temperature", tileFans: "Ventilazione", tileNetwork: "Rete", tileSystem: "Sistema",
      knownDevices: "dispositivi noti", familyDelta: "Freebox Delta", familyRevolution: "Freebox Revolution", familyMini: "Freebox Mini 4K", familyOne: "Freebox One",
      familyPop: "Freebox Pop", familyPopS: "Freebox Pop S", familyUltra: "Freebox Ultra", familyUltraEssentiel: "Freebox Ultra Essentiel", familyGeneric: "Freebox Server",
      noteV7: "Freebox Server v7 · Player Devialet", noteV6: "Freebox Server v6", noteMini: "Freebox Server Mini 4K", noteOne: "Freebox Server One", noteV8: "Freebox Server v8", noteV9: "Freebox Server v9",
      mediaFtth: "Fibra", mediaXdsl: "xDSL", mediaBackup: "Backup 4G", exploded: "Vista esplosa",
      heroServer: "Server", heroPlayer: "Player Devialet", playerState: "Player", playerVolume: "Volume",
      nowPlaying: "In corso", noArtwork: "Nessuna immagine della trasmissione", playerIdle: "Nessuna riproduzione", appBrowser: "Browser",
      sortName: "Nome", sortLink: "Connessione", sortSeen: "Visto", filterAll: "Tutti", filter24: "Wi-Fi 2.4", filter5: "Wi-Fi 5", filterEth: "Ethernet", filterRep: "Ripetitore",
      dect: "DECT", dectRing: "Far squillare", dectStop: "Ferma", batteries: "Batterie", lanPorts: "Porte LAN", alertsTitle: "Avvisi",
      lastSeen: "Visto", signal: "Segnale", vendor: "Produttore", mac: "MAC", closeSheet: "Chiudi", moreInfo: "Dettagli",
      wifiStateOn: "Wi-Fi attivo", wifiStateOff: "Wi-Fi spento", lowBattery: "Batteria scarica", diskLow: "Disco quasi pieno",
      handset: "Combinato", onHook: "Riagganciato", offHook: "Sganciato", hookUnknown: "Stato sconosciuto", ringing: "Squilla",
      listenPhone: "Sul mio telefono", listenPlayer: "Sul Player", markVmRead: "Letto", deleteVm: "Elimina", phoneActions: "Telefono",
      chipOnline: "Online", chipOffline: "Disconnesso", voicemailUnread: "Segreteria non letta",
      ethernet: "Ethernet", repeaterLink: "Ripetitore", legendDown: "Download", legendUp: "Upload",
      hourAgo: "-60 min", halfHour: "-30 min", now: "Adesso", shuttersClosedOne: "chiusa", shuttersClosedMany: "chiuse", detectorsAlertOne: "aperto", detectorsAlertMany: "aperti",
    },
    nl: {
      subtitle: "Freebox-overzicht", connection: "Verbinding", connected: "Verbonden", disconnected: "Onbereikbaar",
      download: "Download", upload: "Upload", devicesOnline: "Apparaten online", missed: "Gemiste oproepen",
      alarm: "Alarm", wifi: "Wi-Fi", wifiOn: "Wi-Fi aan", wifiOff: "Wi-Fi uit",
      overview: "Overzicht", network: "Netwerk", devices: "Apparaten", phone: "Telefoon", home: "Huis", tv: "Tv",
      server: "Freebox Server", bandwidth: "Bandbreedte, laatste uur", historyEmpty: "Geschiedenis verschijnt bij de eerste metingen.",
      ipv4: "Extern IP", uptime: "Uptime", temperatures: "Temperaturen", fans: "Ventilatoren", disks: "Schijven",
      networks: "Netwerken", clients: "Clients", search: "Zoek een apparaat", showOffline: "Offline tonen",
      hideOffline: "Offline verbergen", online: "Online", offline: "Offline", noDevice: "Geen apparaat.",
      recentCalls: "Recente oproepen", voicemail: "Voicemail", unread: "Ongelezen", noCalls: "Geen recente oproep.",
      noVoicemail: "Geen voicemail.", callsUnavailable: "Oproepgeschiedenis niet beschikbaar.", hiddenNumber: "Nummer verborgen",
      incoming: "Inkomend", outgoing: "Uitgaand", missedCall: "Gemist", today: "Vandaag", yesterday: "Gisteren",
      play: "Afspelen", player: "Player", noPlayer: "Geen Player gevonden.", noHome: "Geen Home-apparaat.",
      repeaters: "Repeaters", noRepeater: "Geen repeater.", pvr: "Tv-opnames", noPvr: "Geen geplande opname.",
      actions: "Acties", groupFreebox: "Freebox", groupWifi: "Wi-Fi", groupPhone: "Telefoon",
      reboot: "Herstarten", reload: "Herladen", wifiToggle: "Wi-Fi", markRead: "Gelezen",
      ringFxs: "FXS bellen", stopFxs: "FXS stoppen", confirmTitle: "Deze actie bevestigen",
      confirmReboot: "Freebox herstarten? Het netwerk valt enkele minuten weg.",
      confirmReload: "Freebox Homexa herladen? Entiteiten zijn kort niet beschikbaar.",
      confirmWifiOff: "Wi-Fi uitzetten? Draadloze clients worden verbroken.",
      confirm: "Bevestigen", cancel: "Annuleren", entry: "Freebox", empty: "Nog geen Freebox Homexa-entiteit.",
      emptyHint: "Voeg de integratie toe en zet dit paneel aan in de opties.", menu: "Menu", live: "Live",
      loading: "Laden", open: "Openen", close: "Sluiten", stop: "Stop", closed: "Dicht", stateOpen: "Open",
      unavailable: "Niet beschikbaar", alerts: "Meldingen", noAlerts: "Geen actieve melding", signal: "Signaal",
      armed_home: "Thuis", armed_away: "Afwezig", disarmed: "Uit", triggered: "Geactiveerd",
      playing: "Afspelen", paused: "Pauze", idle: "Inactief", off: "Uit", standby: "Stand-by", on: "Aan", streaming: "Streamen",
      detectors: "Detectoren", shutters: "Rolluiken", cameras: "Camera's", remote: "Afstandsbediening",
      mute: "Dempen", unmute: "Geluid aan", volume: "Volume", selectPlayer: "Player", tntMissing: "Tv-gids niet beschikbaar.",
      keyHome: "Home", keyBack: "Terug", keyOk: "OK", keyUp: "Omhoog", keyDown: "Omlaag", keyLeft: "Links", keyRight: "Rechts", keyPower: "Aan/uit",
      powerOn: "Uitzetten", powerOff: "Aanzetten", powerUnsupported: "Aan/uit niet beschikbaar",
      keyChUp: "Zender +", keyChDown: "Zender -", keyVolUp: "Volume +", keyVolDown: "Volume -", keyMute: "Dempen", keyPrev: "Vorige", keyPlay: "Afspelen / pauze", keyNext: "Volgende",
      box: "Mijn Freebox", navBox: "Mijn box", navOverview: "Home", navNetwork: "Net", navDevices: "Apps", navWifi: "Wi-Fi", navPhone: "Tel.", navHome: "Huis", navTv: "Tv",
      statusNormal: "Normaal", statusAnomaly: "Afwijking", fanCallout: "Ventilator", cpuCallout: "CPU", wifiCallout: "Wi-Fi", ethCallout: "Ethernet", mediaCallout: "Glasvezel / xDSL", systemCallout: "Systeem",
      portsUp: "verbonden", history24: "Laatste 24 u", tileInternet: "Internet", tileTemps: "Temperaturen", tileFans: "Koeling", tileNetwork: "Netwerk", tileSystem: "Systeem",
      knownDevices: "bekende apparaten", familyDelta: "Freebox Delta", familyRevolution: "Freebox Revolution", familyMini: "Freebox Mini 4K", familyOne: "Freebox One",
      familyPop: "Freebox Pop", familyPopS: "Freebox Pop S", familyUltra: "Freebox Ultra", familyUltraEssentiel: "Freebox Ultra Essentiel", familyGeneric: "Freebox Server",
      noteV7: "Freebox Server v7 · Player Devialet", noteV6: "Freebox Server v6", noteMini: "Freebox Server Mini 4K", noteOne: "Freebox Server One", noteV8: "Freebox Server v8", noteV9: "Freebox Server v9",
      mediaFtth: "Glasvezel", mediaXdsl: "xDSL", mediaBackup: "4G-backup", exploded: "Explosietekening",
      heroServer: "Server", heroPlayer: "Player Devialet", playerState: "Player", playerVolume: "Volume",
      nowPlaying: "Nu", noArtwork: "Geen uitzendbeeld", playerIdle: "Niets speelt", appBrowser: "Browser",
      sortName: "Naam", sortLink: "Verbinding", sortSeen: "Gezien", filterAll: "Alles", filter24: "Wi-Fi 2.4", filter5: "Wi-Fi 5", filterEth: "Ethernet", filterRep: "Repeater",
      dect: "DECT", dectRing: "Handsets bellen", dectStop: "Stop", batteries: "Batterijen", lanPorts: "LAN-poorten", alertsTitle: "Meldingen",
      lastSeen: "Gezien", signal: "Signaal", vendor: "Fabrikant", mac: "MAC", closeSheet: "Sluiten", moreInfo: "Details",
      wifiStateOn: "Wi-Fi aan", wifiStateOff: "Wi-Fi uit", lowBattery: "Batterij laag", diskLow: "Schijf bijna vol",
      handset: "Handset", onHook: "Ingelegd", offHook: "Opgenomen", hookUnknown: "Status onbekend", ringing: "Gaat over",
      listenPhone: "Op mijn telefoon", listenPlayer: "Op de Player", markVmRead: "Gelezen", deleteVm: "Verwijderen", phoneActions: "Telefoon",
      chipOnline: "Online", chipOffline: "Verbroken", voicemailUnread: "Ongelezen voicemail",
      ethernet: "Ethernet", repeaterLink: "Repeater", legendDown: "Download", legendUp: "Upload",
      hourAgo: "-60 min", halfHour: "-30 min", now: "Nu", shuttersClosedOne: "dicht", shuttersClosedMany: "dicht", detectorsAlertOne: "open", detectorsAlertMany: "open",
    },
  };

  const PAGE_ICON = {
    box: "mdi:router-wireless", overview: "mdi:view-dashboard-outline", network: "mdi:lan", devices: "mdi:devices",
    wifi: "mdi:wifi", phone: "mdi:phone", home: "mdi:home-outline", tv: "mdi:television",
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
  function plural(hass, count, oneKey, manyKey) {
    return t(hass, count === 1 ? oneKey : manyKey);
  }
  function stateChip(label, tone) {
    return `<span class="state-chip ${tone || ""}">${esc(label)}</span>`;
  }
  function esc(value) {
    return String(value ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  }
  function icon(name) { return `<ha-icon icon="${esc(name)}"></ha-icon>`; }
  function badge(name, tone) { return `<span class="ico ${tone || ""}">${icon(name)}</span>`; }
  function registry(hass, id) { return ((hass && hass.entities) || {})[id] || {}; }
  function stateOf(hass, id) { return hass && id && hass.states ? hass.states[id] || null : null; }
  function rawName(hass, id) {
    const st = stateOf(hass, id);
    const friendly = st && st.attributes && st.attributes.friendly_name;
    return typeof friendly === "string" && friendly ? friendly : id;
  }
  function displayName(hass, id) {
    return rawName(hass, id).replace(/\s+en ligne$/i, "").replace(/\s+online$/i, "").trim();
  }
  function known(st) { return !!st && st.state !== "unavailable" && st.state !== "unknown" && st.state !== ""; }
  function num(st) { if (!known(st)) return null; const value = Number(st.state); return Number.isFinite(value) ? value : null; }
  function unit(st, fallback) {
    const value = st && st.attributes && st.attributes.unit_of_measurement;
    return typeof value === "string" && value ? value : fallback;
  }
  function localeOf(hass) {
    const lang = langOf(hass);
    return lang === "en" ? "en-GB" : lang === "fr" ? "fr-FR" : lang;
  }
  function fmtRate(hass, st) {
    const value = num(st);
    if (value === null) return "—";
    const lang = langOf(hass);
    let amount = value;
    let label = lang === "fr" ? "ko/s" : "kB/s";
    if (Math.abs(value) >= 1000) {
      amount = value / 1000;
      label = lang === "fr" ? "Mo/s" : "MB/s";
    }
    const digits = Number.isInteger(amount) ? 0 : 1;
    return `${amount.toLocaleString(localeOf(hass), { maximumFractionDigits: digits, minimumFractionDigits: digits ? 1 : 0 })} ${label}`;
  }
  function fmtUptime(hass, st) {
    const value = num(st);
    if (value === null || value < 0) return "—";
    const seconds = Math.floor(value);
    const days = Math.floor(seconds / 86400);
    const hours = Math.floor((seconds % 86400) / 3600);
    const dayUnit = langOf(hass) === "fr" ? "j" : "d";
    if (days) return `${days} ${dayUnit} ${hours} h`;
    if (hours) return `${hours} h`;
    return `${Math.floor((seconds % 3600) / 60)} min`;
  }
  const TYPE_ICON = {
    device_laptop: "mdi:laptop", device_smartphone: "mdi:cellphone", device_television: "mdi:television",
    device_vg_console: "mdi:gamepad-variant", device_tablet: "mdi:tablet", device_workstation: "mdi:desktop-tower-monitor",
    device_printer: "mdi:printer", device_nas: "mdi:nas", device_ip_camera: "mdi:cctv", device_ip_phone: "mdi:phone-voip",
    device_freebox_player: "mdi:television-guide", device_freebox_delta: "mdi:television-guide", device_freebox_hd: "mdi:television-guide",
    device_freebox_mini: "mdi:television-guide", device_networking_device: "mdi:lan", device_freebox_wifi: "mdi:access-point",
    device_router: "mdi:router-wireless", device_multimedia_device: "mdi:play-network",
  };
  function deviceIcon(hass, id, name) {
    const key = String(registry(hass, id).translation_key || "");
    if (TYPE_ICON[key]) return TYPE_ICON[key];
    const text = name.toLowerCase();
    if (/camera|caméra|camera|ipcams?|ipcam/.test(text)) return "mdi:cctv";
    if (/gateway|passerelle|hub|legrand/.test(text)) return "mdi:home-automation";
    if (/zigbee|slzb|coordinator|zha|mr4u/.test(text)) return "mdi:zigbee";
    if (/printer|imprimante/.test(text)) return "mdi:printer";
    if (/\bnas\b|synology|qnap/.test(text)) return "mdi:nas";
    if (/repeater|répéteur|repeteur|wifi/.test(text) && /freebox|répéteur|repeater/.test(text)) return "mdi:access-point";
    if (/freebox player|player freebox|delta|pop/.test(text)) return "mdi:television-guide";
    if (/freebox|server/.test(text)) return "mdi:router-wireless";
    if (/cisco|ubiquiti|unifi|switch|routeur|router/.test(text)) return "mdi:lan";
    if (/phone|téléphone|telephone|iphone|pixel|smartphone/.test(text)) return "mdi:cellphone";
    if (/ipad|tablet|tablette/.test(text)) return "mdi:tablet";
    if (/\btv\b|télé|television|chromecast/.test(text)) return "mdi:television";
    if (/xbox|playstation|nintendo|console/.test(text)) return "mdi:gamepad-variant";
    if (/laptop|macbook|portable|notebook/.test(text)) return "mdi:laptop";
    if (/desktop|workstation|\bpc\b|imac/.test(text)) return "mdi:desktop-tower-monitor";
    if (/plug|prise|meross|shelly|sonoff|tasmota|esp/.test(text)) return "mdi:power-plug";
    return "mdi:chip";
  }
  function linkKind(hass, id) {
    const attrs = (stateOf(hass, id) && stateOf(hass, id).attributes) || {};
    const parent = String(attrs.connecte_sur || "");
    if (attrs.ap_kind === "repeater" || /r[ée]p[ée]teur|repeater/i.test(parent)) return "repeater";
    if (attrs.connectivity === "ethernet" || attrs.ap_type === "ethernet") return "ethernet";
    const band = String(attrs.wifi_band_label || attrs.wifi_band || "");
    if (/5/.test(band)) return "wifi5";
    if (/2/.test(band)) return "wifi24";
    if (attrs.connectivity === "wifi" || attrs.wifi_band_label) return "wifi";
    return "";
  }
  function deviceDetail(hass, id) {
    const attrs = (stateOf(hass, id) && stateOf(hass, id).attributes) || {};
    const ip = attrs.ip || attrs.ipv4 || "";
    let link = "";
    const parent = String(attrs.connecte_sur || "");
    if (attrs.connectivity === "ethernet" || attrs.ap_type === "ethernet") link = t(hass, "ethernet");
    else if (attrs.ap_kind === "repeater" || /r[ée]p[ée]teur|repeater/i.test(parent)) {
      link = parent ? `${t(hass, "repeaterLink")} · ${parent}` : t(hass, "repeaterLink");
    } else if (attrs.wifi_band_label) link = `Wi-Fi ${attrs.wifi_band_label}`;
    else if (attrs.connectivity === "wifi") link = "Wi-Fi";
    return [ip, link].filter(Boolean).join(" · ");
  }
  function boxModel(hass, ids) {
    const devices = (hass && hass.devices) || {};
    for (const id of ids) {
      const deviceId = registry(hass, id).device_id;
      const device = deviceId && devices[deviceId];
      if (device && typeof device.model === "string" && device.model) return device.model;
    }
    return "";
  }
  function boxIdentity(hass, ids) {
    const devices = (hass && hass.devices) || {};
    const parts = [];
    const seen = new Set();
    (ids || []).forEach((id) => {
      const deviceId = registry(hass, id).device_id;
      if (!deviceId || seen.has(deviceId)) return;
      seen.add(deviceId);
      const device = devices[deviceId];
      if (!device) return;
      ["model", "model_id", "model_name", "hw_version", "name"].forEach((key) => {
        if (typeof device[key] === "string" && device[key]) parts.push(device[key]);
      });
    });
    return parts.join(" ");
  }
  function detectBoxFamily(text) {
    const raw = String(text || "").toLowerCase();
    if (/pop[\s_-]*s\b/.test(raw)) return "pop_s";
    if (/ultra[\s_-]*essentiel/.test(raw)) return "ultra_essentiel";
    if (/\bultra\b|fbxgw9|freebox v9|\bv9\b/.test(raw)) return "ultra";
    if (/\bpop\b|fbxgw8|freebox v8|\bv8\b/.test(raw)) return "pop";
    if (/delta|fbxgw7|freebox v7|\bv7\b/.test(raw)) return "delta";
    if (/mini[\s_-]*4k|\/mini\b|freebox mini/.test(raw)) return "mini";
    if (/freebox one|\/one\b/.test(raw)) return "one";
    if (/r[ée]volution|revolution|freebox v6|server \(v6\)|fbxgw-r[12]\/full|fbxgw1r/.test(raw)) return "revolution";
    return "generic";
  }
  function familyLabel(hass, family) {
    const keys = {
      delta: "familyDelta", revolution: "familyRevolution", mini: "familyMini", one: "familyOne",
      pop: "familyPop", pop_s: "familyPopS", ultra: "familyUltra", ultra_essentiel: "familyUltraEssentiel",
    };
    return t(hass, keys[family] || "familyGeneric");
  }
  function familyNote(hass, family) {
    const keys = {
      delta: "noteV7", revolution: "noteV6", mini: "noteMini", one: "noteOne",
      pop: "noteV8", pop_s: "noteV8", ultra: "noteV9", ultra_essentiel: "noteV9",
    };
    return keys[family] ? t(hass, keys[family]) : "";
  }
  function mediaLabel(hass, raw) {
    const value = String(raw || "").toLowerCase();
    if (value === "ftth" || value === "fiber" || value === "fibre") return t(hass, "mediaFtth");
    if (value === "xdsl" || value === "adsl" || value === "vdsl") return t(hass, "mediaXdsl");
    if (value === "backup_4g") return t(hass, "mediaBackup");
    return typeof raw === "string" && raw ? raw : "";
  }
  function explodedSvg(family, leaders) {
    const spec = {
      delta: { kind: "facet", shell: "#14171c", lid: "#2a3038", accent: "#d4af37", metal: "#a8b0bb", glow: "#d4af37" },
      revolution: { kind: "slab", shell: "#12151a", lid: "#e6ebf1", accent: "#c5ced8", metal: "#9aa6b4", glow: "#94a3b8" },
      mini: { kind: "flat", shell: "#2a3038", lid: "#3d4652", accent: "#5eead4", metal: "#94a3b8", glow: "#2dd4bf" },
      one: { kind: "screen", shell: "#101318", lid: "#1c222b", accent: "#7dd3fc", metal: "#94a3b8", glow: "#38bdf8" },
      pop: { kind: "round", shell: "#f4f0e8", lid: "#ffffff", accent: "#e11d2e", metal: "#94a3b8", glow: "#fb7185" },
      pop_s: { kind: "round", shell: "#f7f4ee", lid: "#ffffff", accent: "#fb7185", metal: "#94a3b8", glow: "#fda4af" },
      ultra: { kind: "tower", shell: "#e8edf2", lid: "#f8fafc", accent: "#38bdf8", metal: "#64748b", glow: "#38bdf8" },
      ultra_essentiel: { kind: "tower", shell: "#eef2f6", lid: "#ffffff", accent: "#22d3ee", metal: "#64748b", glow: "#67e8f9" },
      generic: { kind: "slab", shell: "#334155", lid: "#475569", accent: "#e11d2e", metal: "#94a3b8", glow: "#e11d2e" },
    }[family] || { kind: "slab", shell: "#334155", lid: "#475569", accent: "#e11d2e", metal: "#94a3b8", glow: "#e11d2e" };
    const dark = spec.kind !== "round" && spec.kind !== "tower";
    const ink = dark ? "#f8fafc" : "#1f2937";
    const w = spec.kind === "tower" ? 118 : spec.kind === "flat" ? 168 : spec.kind === "round" ? 176 : spec.kind === "facet" ? 210 : 200;
    const x = 196 - w / 2;
    const iso = (y, h, fill, edge) => {
      const top = `${x + 22},${y} ${x + w - 4},${y} ${x + w - 26},${y + 18} ${x},${y + 18}`;
      const side = `${x + w - 4},${y} ${x + w + 12},${y + 12} ${x + w - 10},${y + h + 12} ${x + w - 26},${y + 18}`;
      const front = `${x},${y + 18} ${x + w - 26},${y + 18} ${x + w - 10},${y + h + 12} ${x - 16},${y + h + 12}`;
      return `<polygon points="${top}" fill="${fill}"></polygon><polygon points="${side}" fill="${edge}" opacity="0.72"></polygon><polygon points="${front}" fill="${fill}" stroke="${edge}" stroke-width="1"></polygon><polygon points="${x + 8},${y + 22} ${x + w - 40},${y + 22} ${x + w - 48},${y + 28} ${x},${y + 28}" fill="#ffffff" opacity="0.16"></polygon>`;
    };
    let cover = "";
    if (spec.kind === "facet") {
      cover = `<polygon points="${x + 36},28 ${x + w - 10},28 ${x + w + 8},52 ${x + w - 18},86 ${x - 6},86 ${x - 24},52" fill="url(#lidGrad)" stroke="${spec.accent}" stroke-width="1.4"></polygon>
        <polygon points="${x - 6},86 ${x + w - 18},86 ${x + w - 4},104 ${x - 20},104" fill="${spec.shell}"></polygon>
        ${[0, 1, 2, 3, 4, 5, 6].map((i) => `<rect x="${x + 28 + i * 16}" y="46" width="7" height="22" rx="2" fill="${spec.accent}" opacity="0.88"></rect>`).join("")}
        <circle cx="${x + w + 28}" cy="62" r="22" fill="#0b0d10" stroke="${spec.accent}" stroke-width="1.2"></circle>
        <circle cx="${x + w + 28}" cy="62" r="14" fill="none" stroke="#6b7280" stroke-width="1.4"></circle>
        <circle cx="${x + w + 28}" cy="62" r="6" fill="${spec.accent}"></circle>`;
    } else if (spec.kind === "round") {
      cover = `<ellipse cx="196" cy="48" rx="${w / 2}" ry="18" fill="url(#lidGrad)" stroke="${spec.accent}" stroke-width="1.2"></ellipse>
        <path d="M${196 - w / 2},48 L${196 - w / 2},78 Q196,98 ${196 + w / 2},78 L${196 + w / 2},48" fill="${spec.shell}"></path>
        <ellipse cx="196" cy="78" rx="${w / 2}" ry="16" fill="${spec.lid}" opacity="0.95"></ellipse>
        <circle cx="196" cy="46" r="5" fill="${spec.accent}"></circle>`;
    } else if (spec.kind === "tower") {
      cover = `<rect x="${x}" y="8" width="${w}" height="108" rx="18" fill="url(#lidGrad)" stroke="${spec.accent}" stroke-width="1.3"></rect>
        <rect x="${x + 12}" y="20" width="${w - 24}" height="8" rx="4" fill="${spec.accent}" opacity="0.9"></rect>
        <rect x="${x + 16}" y="40" width="${w - 32}" height="58" rx="10" fill="#d5dee8"></rect>
        <rect x="${x + 28}" y="54" width="${w - 56}" height="8" rx="4" fill="#94a3b8" opacity="0.7"></rect>`;
    } else if (spec.kind === "screen") {
      cover = `${iso(30, 34, "url(#lidGrad)", spec.metal)}
        <rect x="${x + 28}" y="42" width="${w - 70}" height="22" rx="4" fill="#020617" stroke="${spec.accent}" stroke-width="1"></rect>
        <rect x="${x + 34}" y="48" width="36" height="4" rx="2" fill="${spec.accent}" opacity="0.8"></rect>`;
    } else if (spec.kind === "flat") {
      cover = `${iso(42, 18, "url(#lidGrad)", spec.metal)}`;
    } else {
      cover = `${iso(32, 30, "url(#lidGrad)", spec.accent)}
        <rect x="${x + 16}" y="46" width="${w - 52}" height="8" rx="3" fill="${spec.lid}" opacity="0.9"></rect>`;
    }
    const antennas = spec.kind === "tower"
      ? `<rect x="${x + 18}" y="8" width="4" height="16" rx="2" fill="${spec.metal}"></rect><rect x="${x + w - 22}" y="8" width="4" height="16" rx="2" fill="${spec.metal}"></rect>`
      : `<path d="M${x + 18},36 C${x + 8},18 ${x + 28},10 ${x + 34},28" fill="none" stroke="${spec.metal}" stroke-width="2"></path><path d="M${x + w - 28},36 C${x + w - 8},16 ${x + w - 36},8 ${x + w - 40},28" fill="none" stroke="${spec.metal}" stroke-width="2"></path>`;
    const boardY = spec.kind === "tower" ? 128 : 124;
    const fanY = spec.kind === "tower" ? 268 : 292;
    const baseY = spec.kind === "tower" ? 400 : 430;
    const chips = `<rect x="${x + 24}" y="${boardY + 16}" width="46" height="22" rx="3" fill="#0b1220"></rect>
      <rect x="${x + 78}" y="${boardY + 18}" width="22" height="16" rx="2" fill="#111827"></rect>
      <rect x="${x + 108}" y="${boardY + 18}" width="18" height="16" rx="2" fill="#1e293b"></rect>
      <rect x="${x + w - 78}" y="${boardY + 16}" width="34" height="20" rx="3" fill="#12352a"></rect>
      ${[0, 1, 2, 3, 4].map((i) => `<rect x="${x + 28 + i * 10}" y="${boardY + 44}" width="6" height="10" rx="1" fill="#86efac" opacity="0.7"></rect>`).join("")}`;
    const fan = `<circle cx="132" cy="${fanY}" r="34" fill="url(#fanGrad)" stroke="${spec.metal}" stroke-width="1.2"></circle>
      <circle cx="132" cy="${fanY}" r="22" fill="#0f172a"></circle>
      <circle cx="132" cy="${fanY}" r="6" fill="${spec.accent}"></circle>
      ${[0, 40, 80, 120, 160, 200, 240, 280, 320].map((deg) => {
        const rad = (deg * Math.PI) / 180;
        return `<path d="M132,${fanY} Q${(132 + Math.cos(rad) * 10).toFixed(1)},${(fanY + Math.sin(rad) * 10).toFixed(1)} ${(132 + Math.cos(rad + 0.5) * 20).toFixed(1)},${(fanY + Math.sin(rad + 0.5) * 20).toFixed(1)}" fill="none" stroke="${spec.accent}" stroke-width="2.2"></path>`;
      }).join("")}
      <rect x="188" y="${fanY - 22}" width="78" height="44" rx="6" fill="#1f2937" stroke="${spec.metal}"></rect>
      ${[0, 1, 2, 3, 4, 5, 6].map((i) => `<rect x="${198 + i * 9}" y="${fanY - 16}" width="5" height="32" rx="1" fill="${spec.metal}"></rect>`).join("")}`;
    const base = `${iso(baseY, spec.kind === "flat" ? 22 : 30, spec.shell, spec.metal)}
      <rect x="${x + 10}" y="${baseY + 28}" width="18" height="9" rx="1.5" fill="${spec.accent}"></rect>
      <rect x="${x + 34}" y="${baseY + 28}" width="16" height="9" rx="1.5" fill="${spec.metal}"></rect>
      <rect x="${x + 56}" y="${baseY + 28}" width="16" height="9" rx="1.5" fill="${spec.metal}"></rect>
      <rect x="${x + 78}" y="${baseY + 28}" width="16" height="9" rx="1.5" fill="${spec.metal}"></rect>
      <rect x="${x + 100}" y="${baseY + 28}" width="16" height="9" rx="1.5" fill="${spec.metal}"></rect>
      <circle cx="${x + w - 28}" cy="${baseY + 32}" r="5" fill="#22c55e"></circle>`;
    const lines = (leaders || []).map((item) => `<path d="${item.d}" fill="none" stroke="rgba(226,232,240,.72)" stroke-width="1.2"></path><circle cx="${item.x}" cy="${item.y}" r="3.2" fill="${spec.accent}"></circle>`).join("");
    return `<svg class="box-svg" viewBox="0 0 390 560" role="img" aria-hidden="true">
      <defs>
        <linearGradient id="lidGrad" x1="0" x2="1" y1="0" y2="1"><stop offset="0%" stop-color="${spec.lid}"></stop><stop offset="100%" stop-color="${spec.shell}"></stop></linearGradient>
        <linearGradient id="boardGrad" x1="0" x2="1" y1="0" y2="1"><stop offset="0%" stop-color="#1f8a62"></stop><stop offset="100%" stop-color="#0d3b2c"></stop></linearGradient>
        <radialGradient id="fanGrad" cx="50%" cy="40%" r="60%"><stop offset="0%" stop-color="#cbd5e1"></stop><stop offset="100%" stop-color="#475569"></stop></radialGradient>
        <filter id="softShadow" x="-20%" y="-20%" width="140%" height="150%"><feDropShadow dx="0" dy="10" stdDeviation="8" flood-color="#000" flood-opacity="0.35"></feDropShadow></filter>
        <radialGradient id="halo" cx="50%" cy="50%" r="50%"><stop offset="0%" stop-color="${spec.glow}" stop-opacity="0.28"></stop><stop offset="100%" stop-color="${spec.glow}" stop-opacity="0"></stop></radialGradient>
      </defs>
      <ellipse cx="196" cy="520" rx="120" ry="18" fill="url(#halo)"></ellipse>
      <g filter="url(#softShadow)">${antennas}${cover}</g>
      <g filter="url(#softShadow)">
        <polygon points="${x + 16},${boardY} ${x + w - 6},${boardY} ${x + w - 28},${boardY + 18} ${x - 6},${boardY + 18}" fill="url(#boardGrad)"></polygon>
        <polygon points="${x - 6},${boardY + 18} ${x + w - 28},${boardY + 18} ${x + w - 12},${boardY + 62} ${x - 22},${boardY + 62}" fill="#0f3f30"></polygon>
        ${chips}
      </g>
      <g filter="url(#softShadow)">${fan}</g>
      <g filter="url(#softShadow)">${base}</g>
      ${lines}
    </svg>`;
  }
  function looksLikeNumber(value) { return /^\+?\d[\d\s().-]{6,}$/.test(String(value || "").trim()); }
  function formatPhone(raw) {
    const text = String(raw || "").trim();
    if (!text) return "";
    let digits = text.replace(/\D/g, "");
    if (digits.startsWith("33") && digits.length >= 11) digits = `0${digits.slice(2)}`;
    if (digits.length === 10) return digits.replace(/(\d{2})(?=\d)/g, "$1 ").trim();
    return text;
  }
  function callKind(type) {
    if (type === "missed") return "missedCall";
    if (type === "outgoing") return "outgoing";
    return "incoming";
  }
  function callIcon(type) {
    if (type === "missed") return "mdi:phone-missed";
    if (type === "outgoing") return "mdi:phone-outgoing";
    return "mdi:phone-incoming";
  }
  function assetUrl(hass, path) {
    if (hass && typeof hass.hassUrl === "function") {
      try { return hass.hassUrl(path) || path; } catch (err) { return path; }
    }
    return path;
  }
  function playerAppName(hass, app) {
    return app.nameKey ? t(hass, app.nameKey) : app.name;
  }
  function playerAppsHtml(hass, playerId) {
    return `<div class="apps">${PLAYER_APPS.map((app) => {
      const name = playerAppName(hass, app);
      let mark = `<span class="app-fallback">${esc(app.text || name)}</span>`;
      if (app.logo) {
        mark = `<img class="app-logo-img" src="${esc(assetUrl(hass, app.logo))}" alt=""><span class="app-fallback" hidden>${esc(name)}</span>`;
      } else if (app.path) {
        mark = `<svg class="app-logo-svg" viewBox="0 0 24 24" aria-hidden="true"><path fill="${esc(app.fill || "#ffffff")}" d="${esc(app.path)}"></path></svg>`;
      } else if (app.icon) {
        mark = icon(app.icon);
      }
      return `<button type="button" class="app" data-app-url="${esc(app.url)}" data-entity="${esc(playerId)}" aria-label="${esc(name)}"><span class="app-logo" style="background:${esc(app.bg)}">${mark}</span><span class="app-name">${esc(name)}</span></button>`;
    }).join("")}</div>`;
  }
  function playerPowerMode(st) {
    if (!st || ["unavailable", "unknown"].includes(st.state)) return "";
    const features = Number(st.attributes && st.attributes.supported_features) || 0;
    // Home Assistant MediaPlayerEntityFeature: TURN_ON 128, TURN_OFF 256.
    if ((features & 128) && (features & 256)) return "media";
    return "remote";
  }
  function playerArtwork(hass, st) {
    if (!st || ["off", "standby", "unavailable", "unknown", ""].includes(st.state)) return "";
    const attrs = st.attributes || {};
    // Same sources as the Homexa Player card: HA entity_picture, else media_image_url.
    // The entity already chooses programme poster, channel logo, or app logo.
    const raw = attrs.entity_picture || attrs.media_image_url || "";
    if (typeof raw !== "string") return "";
    let url = raw;
    if (/^\/(?!\/)/.test(raw) && hass && typeof hass.hassUrl === "function") {
      try { url = hass.hassUrl(raw) || raw; } catch (err) { url = raw; }
    }
    if (typeof url !== "string") return "";
    if (/^https?:\/\//i.test(url) || /^\/(?!\/)/.test(url)) return url;
    return "";
  }
  function stateLabel(hass, st) {
    if (!st) return t(hass, "unavailable");
    if (st.state === "unavailable" || st.state === "unknown") return t(hass, "unavailable");
    if (st.state === "open") return t(hass, "stateOpen");
    const mapped = t(hass, st.state);
    return mapped === st.state ? st.state : mapped;
  }
  function ownIds(hass, entryId) {
    const states = (hass && hass.states) || {};
    const reg = (hass && hass.entities) || {};
    const hasRegistry = Object.keys(reg).length > 0;
    return Object.keys(states).filter((id) => {
      const row = reg[id];
      if (!hasRegistry) return true;
      if (!row || row.platform !== DOMAIN) return false;
      return !(entryId && row.config_entry_id && row.config_entry_id !== entryId);
    });
  }
  function entriesOf(hass) {
    const ids = [];
    Object.values((hass && hass.entities) || {}).forEach((row) => {
      if (row && row.platform === DOMAIN && row.config_entry_id && !ids.includes(row.config_entry_id)) ids.push(row.config_entry_id);
    });
    return ids;
  }
  function findKey(hass, ids, key) {
    return ids.find((id) => registry(hass, id).translation_key === key) || "";
  }
  function dedupeByName(items) {
    const seen = new Map();
    items.forEach((item) => {
      const key = item.name.toLocaleLowerCase();
      const prev = seen.get(key);
      if (!prev || (!prev.online && item.online)) seen.set(key, item);
    });
    return [...seen.values()];
  }

  function discoverPanelData(hass, entryId) {
    const ids = ownIds(hass, entryId);
    const rateDown = findKey(hass, ids, "rate_down");
    const rateUp = findKey(hass, ids, "rate_up");
    const wifi = findKey(hass, ids, "wifi") || ids.find((id) => id.startsWith("switch.") && /wifi/i.test(id)) || "";
    const trackers = ids.filter((id) => id.startsWith("device_tracker.")).map((id) => {
      const st = stateOf(hass, id);
      const name = displayName(hass, id);
      const attrs = (st && st.attributes) || {};
      return {
        id, name, online: !!st && (st.state === "home" || st.state === "on"), icon: deviceIcon(hass, id, name),
        detail: deviceDetail(hass, id), link: linkKind(hass, id),
        lastSeen: attrs.last_time_activity || attrs.last_time_reachable || "",
        signal: attrs.wifi_signal_dbm, vendor: attrs.vendor || attrs.manufacturer || "",
        mac: attrs.mac || attrs.mac_address || "", ip: attrs.ip || attrs.ipv4 || "",
      };
    });
    const devices = dedupeByName(trackers).sort((a, b) => Number(b.online) - Number(a.online) || a.name.localeCompare(b.name));
    const cameras = dedupeByName(ids.filter((id) => id.startsWith("camera.")).map((id) => ({
      id, name: displayName(hass, id), online: known(stateOf(hass, id)),
    })));
    const down = stateOf(hass, rateDown);
    const identity = boxIdentity(hass, ids) || boxModel(hass, ids);
    const serverTracker = ids.find((id) => {
      if (!id.startsWith("device_tracker.")) return false;
      const attrs = stateOf(hass, id)?.attributes || {};
      return typeof attrs.connection_type === "string" && attrs.connection_type;
    }) || "";
    return {
      ids, entries: entriesOf(hass), rateDown, rateUp, model: boxModel(hass, ids),
      identity, family: detectBoxFamily(identity), serverTracker,
      ipv4: findKey(hass, ids, "ipv4"), uptime: findKey(hass, ids, "uptime"),
      missed: findKey(hass, ids, "missed"),
      calls: findKey(hass, ids, "calls_log") || ids.find((id) => id.startsWith("sensor.") && stateOf(hass, id)?.attributes?.icon === "mdi:phone-log") || "",
      voicemail: findKey(hass, ids, "voicemail_unread"),
      wifi, wifiBox: findKey(hass, ids, "wifi_box"),
      reboot: findKey(hass, ids, "reboot"), markRead: findKey(hass, ids, "mark_calls_as_read"),
      ringStart: findKey(hass, ids, "start_fxs_ring"), ringStop: findKey(hass, ids, "stop_fxs_ring"),
      dectStart: findKey(hass, ids, "start_dect_ring"), dectStop: findKey(hass, ids, "stop_dect_ring"),
      dect: ids.filter((id) => ["dect_ringing", "dect_off_hook"].includes(registry(hass, id).translation_key)),
      batteries: ids.filter((id) => stateOf(hass, id)?.attributes?.device_class === "battery"),
      lanPorts: ids.filter((id) => String(registry(hass, id).translation_key || "").startsWith("port_link")),
      temperatures: ids.filter((id) => stateOf(hass, id)?.attributes?.device_class === "temperature"),
      fans: ids.filter((id) => registry(hass, id).translation_key === "fan_rpm"),
      disks: ids.filter((id) => registry(hass, id).translation_key === "partition_free_space"),
      devices, onlineCount: devices.filter((item) => item.online).length,
      repeaters: ids.filter((id) => registry(hass, id).translation_key === "repeater_online"),
      players: ids.filter((id) => id.startsWith("media_player.")),
      remotes: ids.filter((id) => String(registry(hass, id).translation_key || "").startsWith("remote_key_")),
      alarms: ids.filter((id) => id.startsWith("alarm_control_panel.")),
      covers: ids.filter((id) => id.startsWith("cover.")),
      cameras,
      detectors: ids.filter((id) => {
        if (!id.startsWith("binary_sensor.")) return false;
        const key = registry(hass, id).translation_key;
        return key === "tamper" || key === "pir" || key === "dws" || /pir|contact|porte|fenetre|mouvement/i.test(id);
      }),
      pvr: ids.filter((id) => typeof stateOf(hass, id)?.attributes?.homexa_pvr === "string"),
      alerts: ids.flatMap((id) => {
        const st = stateOf(hass, id);
        if (!st) return [];
        const key = registry(hass, id).translation_key;
        if (st.state === "unavailable" && (id === rateDown || id.startsWith("alarm_control_panel."))) {
          return [{ id, title: displayName(hass, id), severity: "error" }];
        }
        if (id.startsWith("binary_sensor.") && st.state === "on" && (key === "raid_degraded" || key === "tamper")) {
          return [{ id, title: displayName(hass, id), severity: "warn" }];
        }
        if (id.startsWith("alarm_control_panel.") && st.state === "triggered") {
          return [{ id, title: displayName(hass, id), severity: "error" }];
        }
        if (st.attributes && st.attributes.device_class === "battery" && Number(st.state) <= 20) {
          return [{ id, title: `${displayName(hass, id)} · ${st.state} %`, severity: "warn" }];
        }
        if (registry(hass, id).translation_key === "partition_free_space" && Number(st.state) <= 10) {
          return [{ id, title: displayName(hass, id), severity: "warn" }];
        }
        if (st.state === "unavailable" && id.startsWith("media_player.")) {
          return [{ id, title: displayName(hass, id), severity: "warn" }];
        }
        return [];
      }),
      connected: Boolean(down && down.state !== "unavailable"),
    };
  }

  function chartPoints(values, max, left, top, width, height) {
    return (values || []).map((value, index, list) => {
      const x = left + (list.length < 2 ? 0 : (index / (list.length - 1)) * width);
      const y = top + height - (value / max) * height;
      return [x, y];
    });
  }
  function chart(hass, down, up) {
    const series = [down || [], up || []].filter((item) => item.length > 1);
    if (!series.length) return "";
    const width = 640;
    const height = 188;
    const left = 46;
    const top = 12;
    const plotW = width - left - 12;
    const plotH = 132;
    const max = Math.max(...series.flat(), 1);
    const nice = max >= 1000 ? Math.ceil(max / 100) * 100 : Math.ceil(max / 10) * 10;
    const path = (values) => chartPoints(values, nice, left, top, plotW, plotH).map((pt, index) => `${index ? "L" : "M"}${pt[0].toFixed(1)},${pt[1].toFixed(1)}`).join(" ");
    const area = (values, fill) => {
      const pts = chartPoints(values, nice, left, top, plotW, plotH);
      if (pts.length < 2) return "";
      const line = pts.map((pt, index) => `${index ? "L" : "M"}${pt[0].toFixed(1)},${pt[1].toFixed(1)}`).join(" ");
      return `<path d="${line} L${pts[pts.length - 1][0].toFixed(1)},${top + plotH} L${pts[0][0].toFixed(1)},${top + plotH} Z" fill="${fill}"></path>`;
    };
    const yTicks = [0, 0.5, 1].map((ratio) => {
      const y = top + plotH - ratio * plotH;
      const label = Math.round(nice * ratio).toLocaleString(localeOf(hass));
      return `<line x1="${left}" x2="${left + plotW}" y1="${y}" y2="${y}" class="grid"></line><text x="${left - 6}" y="${y + 4}" text-anchor="end">${esc(label)}</text>`;
    }).join("");
    const xTicks = [[0, t(hass, "hourAgo")], [0.5, t(hass, "halfHour")], [1, t(hass, "now")]].map(([ratio, label]) => {
      const x = left + ratio * plotW;
      return `<text x="${x}" y="${height - 8}" text-anchor="middle">${esc(label)}</text>`;
    }).join("");
    const payload = esc(JSON.stringify({ down: down || [], up: up || [], max: nice }));
    return `<div class="chart-wrap" data-chart="${payload}">
      <div class="legend"><span><i class="swatch down"></i>${esc(t(hass, "legendDown"))}</span><span><i class="swatch up"></i>${esc(t(hass, "legendUp"))}</span></div>
      <svg class="chart" viewBox="0 0 ${width} ${height}" role="img" aria-label="${esc(t(hass, "bandwidth"))}">
        <defs>
          <linearGradient id="downFill" x1="0" x2="0" y1="0" y2="1"><stop offset="0%" stop-color="var(--primary-color, #e11d2e)" stop-opacity="0.28"></stop><stop offset="100%" stop-color="var(--primary-color, #e11d2e)" stop-opacity="0.02"></stop></linearGradient>
          <linearGradient id="upFill" x1="0" x2="0" y1="0" y2="1"><stop offset="0%" stop-color="var(--success-color, #16a34a)" stop-opacity="0.22"></stop><stop offset="100%" stop-color="var(--success-color, #16a34a)" stop-opacity="0.02"></stop></linearGradient>
        </defs>
        ${yTicks}${xTicks}
        ${area(down, "url(#downFill)")}${area(up, "url(#upFill)")}
        <path d="${path(down)}" fill="none" stroke="var(--primary-color, #e11d2e)" stroke-width="2.5"></path>
        <path d="${path(up)}" fill="none" stroke="var(--success-color, #16a34a)" stroke-width="2.5"></path>
        <line class="hover-line" x1="0" x2="0" y1="${top}" y2="${top + plotH}" hidden></line>
      </svg>
      <div class="chart-tip" hidden></div>
    </div>`;
  }
  function spark(values, color) {
    if (!values || values.length < 2) return "";
    const max = Math.max(...values, 1);
    const pts = values.map((value, index) => {
      const x = (index / (values.length - 1)) * 120;
      const y = 34 - (value / max) * 28;
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    });
    return `<svg class="spark" viewBox="0 0 120 36" aria-hidden="true"><polyline fill="none" stroke="${color}" stroke-width="2" points="${pts.join(" ")}"></polyline></svg>`;
  }
  function sparkRange(values, color) {
    if (!values || values.length < 2) return "";
    let min = values[0];
    let max = values[0];
    values.forEach((value) => { if (value < min) min = value; if (value > max) max = value; });
    const span = max - min || 1;
    const pts = values.map((value, index) => {
      const x = (index / (values.length - 1)) * 120;
      const y = 32 - ((value - min) / span) * 26;
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    });
    return `<svg class="spark temp-spark" viewBox="0 0 120 36" aria-hidden="true"><polyline fill="none" stroke="${color}" stroke-width="2" points="${pts.join(" ")}"></polyline></svg>`;
  }
  function historyValues(points) {
    return (points || []).map((point) => Number(point && (point.s ?? point.state))).filter((value) => Number.isFinite(value));
  }
  async function loadHistory(hass, entityId, hours) {
    if (!hass || !entityId || typeof hass.callWS !== "function") return [];
    const end = new Date();
    const start = new Date(end.getTime() - (hours || 1) * 3600000);
    try {
      const response = await hass.callWS({
        type: "history/history_during_period", start_time: start.toISOString(), end_time: end.toISOString(),
        entity_ids: [entityId], minimal_response: true, no_attributes: true,
      });
      if (response && Array.isArray(response[entityId])) return historyValues(response[entityId]);
      if (Array.isArray(response) && Array.isArray(response[0])) return historyValues(response[0]);
    } catch (err) { return []; }
    return [];
  }
  async function loadCalls(hass, entityId) {
    if (!hass || !entityId || typeof hass.callWS !== "function") return { calls: [], error: false };
    try {
      const response = await hass.callWS({ type: "freebox_homexa/calls", entity_id: entityId, limit: 20, include_number: true });
      return { calls: Array.isArray(response && response.calls) ? response.calls : [], error: false };
    } catch (err) { return { calls: [], error: true }; }
  }

  function whenLabel(hass, iso) {
    const date = new Date(iso);
    if (!iso || Number.isNaN(date.getTime())) return { day: "", time: "" };
    const now = new Date();
    const yesterday = new Date(now); yesterday.setDate(now.getDate() - 1);
    const same = (a, b) => a.getFullYear() === b.getFullYear() && a.getMonth() === b.getMonth() && a.getDate() === b.getDate();
    const time = date.toLocaleTimeString(langOf(hass), { hour: "2-digit", minute: "2-digit" });
    const day = same(date, now) ? t(hass, "today") : same(date, yesterday) ? t(hass, "yesterday") : date.toLocaleDateString(langOf(hass), { weekday: "short", day: "numeric", month: "short" });
    return { day, time };
  }
  function durationLabel(sec) {
    const value = Number(sec) || 0;
    if (value <= 0) return "";
    const minutes = Math.floor(value / 60);
    return minutes ? `${minutes} min ${String(value % 60).padStart(2, "0")}` : `${value} s`;
  }

  function renderCalls(hass, calls) {
    if (!calls.length) return `<div class="empty-mini">${icon("mdi:phone-outline")}<p>${esc(t(hass, "noCalls"))}</p></div>`;
    let lastDay = "";
    return calls.map((call) => {
      const when = whenLabel(hass, call.datetime);
      const head = when.day && when.day !== lastDay ? `<div class="day-head">${esc(when.day)}</div>` : "";
      lastDay = when.day || lastDay;
      const named = call.name && call.name !== "Inconnu" && !looksLikeNumber(call.name);
      const title = named ? call.name : (formatPhone(call.number) || t(hass, "hiddenNumber"));
      const sub = [named && call.number ? formatPhone(call.number) : "", t(hass, callKind(call.type)), durationLabel(call.duration)].filter(Boolean).join(" · ");
      return `${head}<div class="call ${esc(call.type || "accepted")}">
        <span class="call-ico">${icon(callIcon(call.type))}</span>
        <div class="call-main"><div class="call-name">${esc(title)}${call.new ? `<span class="badge">${esc(t(hass, "unread"))}</span>` : ""}</div><div class="muted">${esc(sub)}</div></div>
        <div class="call-time">${esc(when.time)}</div>
      </div>`;
    }).join("");
  }

  function heroPhoto(family, heroView) {
    // Référence matérielle Delta : « Dans les entrailles de la Freebox Delta », Deus Ex Silicium, https://www.youtube.com/watch?v=t0GSFu0ESD8
    if (family === "delta" && heroView === "player") return "/freebox_homexa/img/delta_player.webp";
    if (family === "delta") return "/freebox_homexa/img/delta_server.webp";
    // Illustration Pop S d'après l'idée d'Alexandre Feraud (groupe Home Assistant - France).
    if (family === "pop_s") return "/freebox_homexa/img/pop_s.webp";
    return "";
  }
  function heroAnchors(family, heroView) {
    if (family === "delta" && heroView === "player") {
      return {
        player: { x: 50, y: 62, cx: 4, cy: 58 },
        volume: { x: 62, y: 58, cx: 72, cy: 48 },
      };
    }
    if (family === "pop_s") {
      return {
        sys: { x: 50, y: 20, cx: 62, cy: 4 },
        fan: { x: 36, y: 46, cx: 2, cy: 34 },
        cpu: { x: 58, y: 46, cx: 68, cy: 34 },
        wifi: { x: 30, y: 60, cx: 2, cy: 54 },
        media: { x: 38, y: 66, cx: 2, cy: 74 },
        eth: { x: 56, y: 66, cx: 62, cy: 78 },
      };
    }
    return {
      wifi: { x: 50, y: 16, cx: 3, cy: 8 },
      cpu: { x: 48, y: 40, cx: 72, cy: 28 },
      fan: { x: 63, y: 48, cx: 3, cy: 42 },
      eth: { x: 36, y: 70, cx: 70, cy: 64 },
      media: { x: 58, y: 66, cx: 3, cy: 70 },
      sys: { x: 48, y: 84, cx: 68, cy: 84 },
    };
  }
  function cpuSensor(hass, ids) {
    return ids.find((id) => /cpu/i.test(displayName(hass, id)) || /cpu/i.test(id)) || ids[0] || "";
  }
  function statusTone(ok) { return ok ? "ok" : "bad"; }
  function renderBoxPage(hass, data, view) {
    const family = data.family || "generic";
    const note = familyNote(hass, family);
    const fanId = data.fans[0] || "";
    const fanState = stateOf(hass, fanId);
    const fanValue = num(fanState);
    const cpuId = cpuSensor(hass, data.temperatures);
    const cpuState = stateOf(hass, cpuId);
    const cpuValue = num(cpuState);
    const wifiState = stateOf(hass, data.wifi);
    const ports = data.lanPorts || [];
    const portsUp = ports.filter((id) => stateOf(hass, id)?.state === "on").length;
    const mediaRaw = data.serverTracker ? stateOf(hass, data.serverTracker)?.attributes?.connection_type : "";
    const media = mediaLabel(hass, mediaRaw);
    const uptimeState = stateOf(hass, data.uptime);
    const callouts = [];
    if (fanId && fanValue !== null) callouts.push({ key: "fan", label: t(hass, "fanCallout"), value: `${fanValue.toLocaleString(localeOf(hass))} rpm`, id: fanId });
    if (cpuId && cpuValue !== null) callouts.push({ key: "cpu", label: t(hass, "cpuCallout"), value: `${cpuValue.toLocaleString(localeOf(hass))} °C`, id: cpuId });
    if (data.wifi && wifiState && known(wifiState)) callouts.push({ key: "wifi", label: t(hass, "wifiCallout"), value: wifiState.state === "on" ? t(hass, "wifiOn") : t(hass, "wifiOff"), id: data.wifi });
    if (ports.length) callouts.push({ key: "eth", label: t(hass, "ethCallout"), value: `${portsUp}/${ports.length} ${t(hass, "portsUp")}`, id: ports[0] });
    if (media) callouts.push({ key: "media", label: t(hass, "mediaCallout"), value: media, id: data.serverTracker });
    if (data.uptime && known(uptimeState)) callouts.push({ key: "sys", label: t(hass, "systemCallout"), value: fmtUptime(hass, uptimeState), id: data.uptime });
    const temps = data.temperatures.map((id) => {
      const st = stateOf(hass, id);
      const value = num(st);
      const history = (view.tempHistory && view.tempHistory[id]) || [];
      return `<button class="temp-row" data-more="${esc(id)}"><span>${esc(displayName(hass, id))}</span><strong>${value === null ? esc(t(hass, "unavailable")) : `${esc(value.toLocaleString(localeOf(hass)))} °C`}</strong>${sparkRange(history, "var(--primary-color, #e11d2e)")}</button>`;
    }).join("");
    const tiles = [];
    if (data.rateDown || data.ipv4) {
      const ok = Boolean(data.connected);
      tiles.push({ key: "net", title: t(hass, "tileInternet"), tone: statusTone(ok), detail: ok ? t(hass, "connected") : t(hass, "disconnected") });
    }
    if (data.temperatures.length) {
      const ok = data.temperatures.every((id) => known(stateOf(hass, id)));
      tiles.push({ key: "temp", title: t(hass, "tileTemps"), tone: statusTone(ok), detail: ok ? t(hass, "statusNormal") : t(hass, "statusAnomaly") });
    }
    if (data.fans.length) {
      const ok = data.fans.every((id) => {
        const value = num(stateOf(hass, id));
        return value !== null && value > 0;
      });
      tiles.push({ key: "fan", title: t(hass, "tileFans"), tone: statusTone(ok), detail: ok ? t(hass, "statusNormal") : t(hass, "statusAnomaly") });
    }
    if (data.devices.length) {
      tiles.push({ key: "lan", title: t(hass, "tileNetwork"), tone: statusTone(data.connected), detail: `${data.devices.length} ${t(hass, "knownDevices")}` });
    }
    if (data.uptime) {
      const ok = known(uptimeState);
      tiles.push({ key: "sys", title: t(hass, "tileSystem"), tone: statusTone(ok), detail: ok ? t(hass, "statusNormal") : t(hass, "unavailable") });
    }
    const heroView = family === "delta" && view.heroView === "player" ? "player" : "server";
    const photo = heroPhoto(family, heroView);
    const playerId = data.players[0] || "";
    const playerState = stateOf(hass, playerId);
    const playerCallouts = [];
    if (heroView === "player" && playerId && playerState && known(playerState)) {
      playerCallouts.push({ key: "player", label: t(hass, "playerState"), value: stateLabel(hass, playerState), id: playerId });
      const volume = playerState.attributes && typeof playerState.attributes.volume_level === "number" ? Math.round(playerState.attributes.volume_level * 100) : null;
      if (volume !== null) playerCallouts.push({ key: "volume", label: t(hass, "playerVolume"), value: `${volume} %`, id: playerId });
    }
    const shown = heroView === "player" ? playerCallouts : callouts;
    const map = heroAnchors(family, heroView);
    const leaders = shown.map((item) => map[item.key]).filter(Boolean);
    const toggle = family === "delta" ? `<div class="hero-toggle" role="tablist"><button class="chip ${heroView === "server" ? "active" : ""}" data-hero="server">${esc(t(hass, "heroServer"))}</button><button class="chip ${heroView === "player" ? "active" : ""}" data-hero="player">${esc(t(hass, "heroPlayer"))}</button></div>` : "";
    const stage = photo
      ? `<div class="box-stage photo"><img class="box-photo" src="${esc(photo)}" alt="" loading="lazy" /><svg class="leaders" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">${leaders.map((item) => `<path d="M${item.cx},${item.cy} L${item.x},${item.y}" fill="none" stroke="rgba(226,232,240,.8)" stroke-width="0.35"></path><circle cx="${item.x}" cy="${item.y}" r="0.7" fill="#f8fafc"></circle>`).join("")}</svg>${shown.map((item) => {
        const spot = map[item.key] || { cx: 8, cy: 8 };
        return `<button class="callout callout-${item.key}" style="left:${spot.cx}%;top:${spot.cy}%" data-more="${esc(item.id)}"><small>${esc(item.label)}</small><strong>${esc(item.value)}</strong></button>`;
      }).join("")}</div>`
      : `<div class="box-stage">${explodedSvg(family, callouts.map((item) => ({ x: 160, y: 160, d: "M80,80 L160,160" })))}${callouts.map((item) => `<button class="callout callout-${item.key}" data-more="${esc(item.id)}"><small>${esc(item.label)}</small><strong>${esc(item.value)}</strong></button>`).join("")}</div>`;
    return `<section class="box-hero">
      <div class="box-hero-head"><div><p class="box-kicker">${esc(t(hass, "box"))} · ${esc(t(hass, "exploded"))}</p><h2>${esc(familyLabel(hass, family))}</h2>${note ? `<p class="box-note">${esc(note)}</p>` : ""}${toggle}</div><span class="live-pill ${data.connected ? "on" : "off"}"><i></i>${esc(data.connected ? t(hass, "chipOnline") : t(hass, "chipOffline"))}</span></div>
      ${stage}
    </section>
    ${data.temperatures.length ? `<section class="card"><div class="card-title">${badge("mdi:thermometer")} ${esc(t(hass, "temperatures"))} <span class="chip">${esc(t(hass, "history24"))}</span></div>${temps}</section>` : ""}
    ${tiles.length ? `<section class="status-row">${tiles.map((tile) => `<article class="status-tile ${tile.tone}"><small>${esc(tile.title)}</small><strong>${esc(tile.tone === "ok" ? t(hass, "statusNormal") : t(hass, "statusAnomaly"))}</strong>${tile.detail && tile.detail !== t(hass, "statusNormal") && tile.detail !== t(hass, "statusAnomaly") ? `<span>${esc(tile.detail)}</span>` : ""}</article>`).join("")}</section>` : ""}`;
  }

  function renderPanelHtml(hass, data, view) {
    const title = view.title || "Freebox Homexa";
    const narrow = Boolean(view.narrow);
    const page = PAGES.includes(view.page) ? view.page : "overview";
    if (!data.ids.length) {
      return `<div class="shell ${narrow ? "narrow" : ""}"><header class="topbar">${narrow ? `<button class="icon-btn" data-action="menu" aria-label="${esc(t(hass, "menu"))}">${icon("mdi:menu")}</button>` : ""}<div><h1>${esc(title)}</h1><p class="sub">${esc(t(hass, "subtitle"))}</p></div></header><div class="card empty">${icon("mdi:router-wireless")}<h2>${esc(t(hass, "empty"))}</h2><p>${esc(t(hass, "emptyHint"))}</p></div></div>`;
    }
    const down = stateOf(hass, data.rateDown);
    const up = stateOf(hass, data.rateUp);
    const wifi = stateOf(hass, data.wifi);
    const alarm = data.alarms[0] ? stateOf(hass, data.alarms[0]) : null;
    const missed = stateOf(hass, data.missed);
    const navLabel = { box: "navBox", overview: "navOverview", network: "navNetwork", devices: "navDevices", wifi: "navWifi", phone: "navPhone", home: "navHome", tv: "navTv" };
    const nav = `<nav class="nav" aria-label="${esc(title)}">${PAGES.map((id) => `<button class="nav-btn ${page === id ? "active" : ""}" data-page="${id}">${badge(PAGE_ICON[id])}<span>${esc(t(hass, narrow ? navLabel[id] : id))}</span></button>`).join("")}</nav>`;
    const entries = data.entries.length > 1 ? `<div class="entry-tabs">${data.entries.map((id, index) => `<button class="chip ${id === view.entryId ? "active" : ""}" data-entry="${esc(id)}">${esc(t(hass, "entry"))} ${index + 1}</button>`).join("")}</div>` : "";
    const vmState = stateOf(hass, data.voicemail);
    const alarmTone = !alarm ? "" : alarm.state === "triggered" ? "bad" : alarm.state === "disarmed" ? "ok" : "warn";
    const kpis = `<section class="kpi-grid">
      <article class="kpi ${data.connected ? "ok" : "bad"}"><div class="kpi-label">${esc(t(hass, "connection"))}</div><div class="kpi-value">${esc(data.connected ? t(hass, "connected") : t(hass, "disconnected"))}</div><div class="kpi-sub">${esc(fmtUptime(hass, stateOf(hass, data.uptime)))}</div></article>
      <article class="kpi ok"><div class="kpi-label">${esc(t(hass, "download"))}</div><div class="kpi-value">${esc(fmtRate(hass, down))}</div>${spark(view.historyDown, "var(--primary-color, #e11d2e)")}<div class="kpi-sub">${esc(t(hass, "upload"))} ${esc(fmtRate(hass, up))}</div></article>
      <article class="kpi ${wifi && wifi.state === "on" ? "ok" : "warn"}"><div class="kpi-label">${esc(t(hass, "wifi"))}</div><div class="kpi-value">${esc(wifi && wifi.state === "on" ? t(hass, "wifiOn") : t(hass, "wifiOff"))}</div><div class="kpi-sub">${esc(t(hass, "devicesOnline"))} · ${data.onlineCount}</div></article>
      <article class="kpi ${Number(missed && missed.state) > 0 ? "warn" : "ok"}"><div class="kpi-label">${esc(t(hass, "missed"))}</div><div class="kpi-value">${esc(missed ? missed.state : "—")}</div><div class="kpi-sub">${esc(t(hass, "voicemailUnread"))} · ${esc(vmState ? vmState.state : "0")}</div></article>
      <article class="kpi ${alarmTone}"><div class="kpi-label">${esc(t(hass, "alarm"))}</div><div class="kpi-value">${esc(alarm ? stateLabel(hass, alarm) : "—")}</div><div class="kpi-sub">${icon("mdi:shield-home")} ${esc(t(hass, "home"))}</div></article>
    </section>`;

    const chartCard = `<section class="card span-2"><div class="card-title">${badge("mdi:chart-line")} ${esc(t(hass, "bandwidth"))}</div>${view.loading ? `<div class="skeleton"></div>` : (chart(hass, view.historyDown, view.historyUp) || `<p class="muted">${esc(t(hass, "historyEmpty"))}</p>`)}</section>`;
    const alerts = data.alerts.length ? `<section class="alerts">${data.alerts.map((item) => `<button class="alert ${item.severity}" data-more="${esc(item.id)}">${icon("mdi:alert-outline")}<span>${esc(item.title)}</span></button>`).join("")}</section>` : "";

    const query = (view.query || "").toLowerCase();
    const offline = data.devices.filter((item) => !item.online);
    const linkFilter = view.linkFilter || "";
    const sortKey = view.sortKey || "name";
    const visible = data.devices.filter((item) => (view.showOffline || item.online) && (!query || item.name.toLowerCase().includes(query)) && (!linkFilter || item.link === linkFilter || (linkFilter === "wifi5" && item.link === "wifi5") || (linkFilter === "wifi24" && item.link === "wifi24")))
      .slice()
      .sort((a, b) => {
        if (sortKey === "link") return String(a.link).localeCompare(String(b.link)) || a.name.localeCompare(b.name);
        if (sortKey === "seen") return String(b.lastSeen || "").localeCompare(String(a.lastSeen || "")) || a.name.localeCompare(b.name);
        return a.name.localeCompare(b.name);
      });
    const devices = `<section class="card"><div class="card-title">${badge("mdi:devices")} ${esc(t(hass, "devices"))} <span class="chip">${data.onlineCount}/${data.devices.length}</span></div>
      <input class="search" data-search="1" value="${esc(view.query || "")}" placeholder="${esc(t(hass, "search"))}" />
      <div class="chip-row">${[["", "filterAll"], ["wifi24", "filter24"], ["wifi5", "filter5"], ["ethernet", "filterEth"], ["repeater", "filterRep"]].map(([id, key]) => `<button class="chip ${linkFilter === id ? "active" : ""}" data-link="${id}">${esc(t(hass, key))}</button>`).join("")}</div>
      <div class="chip-row">${[["name", "sortName"], ["link", "sortLink"], ["seen", "sortSeen"]].map(([id, key]) => `<button class="chip ${sortKey === id ? "active" : ""}" data-sort="${id}">${esc(t(hass, key))}</button>`).join("")}</div>
      <div class="device-grid">${visible.map((item) => `<button class="device ${item.online ? "on" : ""}" data-sheet="${esc(item.id)}">${badge(item.icon || "mdi:chip", item.online ? "on" : "")}<span class="device-name">${esc(item.name)}</span><small>${esc(item.detail || (item.online ? t(hass, "online") : t(hass, "offline")))}</small></button>`).join("") || `<div class="empty-mini">${icon("mdi:lan-disconnect")}<p>${esc(t(hass, "noDevice"))}</p></div>`}</div>
      ${offline.length ? `<button class="text-btn" data-action="offline">${esc(view.showOffline ? t(hass, "hideOffline") : `${t(hass, "showOffline")} (${offline.length})`)}</button>` : ""}
    </section>`;

    const wifiBox = stateOf(hass, data.wifiBox);
    const bss = wifiBox && Array.isArray(wifiBox.attributes?.bss) ? wifiBox.attributes.bss : [];
    const wifiCard = `<section class="card"><div class="card-head"><div class="card-title">${badge("mdi:wifi")} ${esc(t(hass, "wifi"))}</div>${data.wifi ? `<button class="toggle ${wifi && wifi.state === "on" ? "on" : ""}" data-action="wifi" data-entity="${esc(data.wifi)}"><span></span></button>` : ""}</div>
      <p class="muted">${esc(wifi && wifi.state === "on" ? t(hass, "wifiOn") : t(hass, "wifiOff"))}</p>
      <div class="tile-grid">${bss.map((item) => `<div class="tile"><strong>${esc(item.ssid || "Wi-Fi")}</strong><small>${esc(item.band || "")}</small></div>`).join("")}</div>
      ${wifiBox && wifiBox.attributes?.clients !== undefined ? `<p class="muted">${esc(t(hass, "clients"))} · ${esc(wifiBox.attributes.clients)}</p>` : ""}</section>`;

    const repeaters = `<section class="card"><div class="card-title">${badge("mdi:access-point")} ${esc(t(hass, "repeaters"))}</div>
      ${data.repeaters.length ? `<div class="tile-grid">${data.repeaters.map((id) => {
        const st = stateOf(hass, id);
        const clients = st && st.attributes && st.attributes.clients;
        const online = st && st.state === "on";
        return `<button class="tile repeater" data-more="${esc(id)}"><span class="dot ${online ? "on" : ""}"></span><strong>${esc(displayName(hass, id))}</strong><small>${esc(online ? t(hass, "online") : t(hass, "offline"))}${clients !== undefined ? ` · ${esc(clients)} ${esc(t(hass, "clients"))}` : ""}</small></button>`;
      }).join("")}</div>` : `<div class="empty-mini">${icon("mdi:access-point-off")}<p>${esc(t(hass, "noRepeater"))}</p></div>`}</section>`;

    const vm = stateOf(hass, data.voicemail);
    const messages = Array.isArray(vm?.attributes?.messages) ? vm.attributes.messages : [];
    const handsetMap = new Map();
    data.dect.forEach((id) => {
      const st = stateOf(hass, id);
      const hid = String(st?.attributes?.handset_id || displayName(hass, id));
      const row = handsetMap.get(hid) || { id: hid, hook: "", ringing: "" };
      if (registry(hass, id).translation_key === "dect_off_hook") row.hook = st ? st.state : "";
      if (registry(hass, id).translation_key === "dect_ringing") row.ringing = st ? st.state : "";
      handsetMap.set(hid, row);
    });
    const phoneActions = (data.dect.length || data.dectStart || data.ringStart) ? `<section class="card"><div class="card-title">${badge("mdi:phone")} ${esc(t(hass, "phoneActions"))}</div>
      <div class="action-row">
        ${data.dectStart ? `<button class="action" data-press="${esc(data.dectStart)}">${icon("mdi:phone-classic")}<span>${esc(t(hass, "dectRing"))}</span></button>` : ""}
        ${data.dectStop ? `<button class="action" data-press="${esc(data.dectStop)}">${icon("mdi:phone-hangup")}<span>${esc(t(hass, "dectStop"))}</span></button>` : ""}
        ${data.ringStart ? `<button class="action" data-press="${esc(data.ringStart)}">${icon("mdi:phone-ring")}<span>${esc(t(hass, "ringFxs"))}</span></button>` : ""}
        ${data.ringStop ? `<button class="action" data-press="${esc(data.ringStop)}">${icon("mdi:phone-hangup")}<span>${esc(t(hass, "stopFxs"))}</span></button>` : ""}
      </div>
      ${[...handsetMap.values()].map((row) => {
        const hook = row.hook === "on" ? t(hass, "offHook") : row.hook === "off" ? t(hass, "onHook") : t(hass, "hookUnknown");
        const ring = row.ringing === "on" ? ` · ${t(hass, "ringing")}` : "";
        return `<div class="line"><span>${esc(t(hass, "handset"))} ${esc(row.id)} · ${esc(hook)}${esc(ring)}</span></div>`;
      }).join("")}
    </section>` : "";
    const phone = `<section class="card phone-card"><div class="card-title">${badge("mdi:phone")} ${esc(t(hass, "recentCalls"))}</div>
      ${view.callsError ? `<p class="muted">${esc(t(hass, "callsUnavailable"))}</p>` : renderCalls(hass, view.calls || [])}
      <div class="card-title subhead">${icon("mdi:voicemail")} ${esc(t(hass, "voicemail"))} <span class="chip">${esc(vm ? vm.state : "0")}</span></div>
      ${messages.length ? messages.slice(0, 6).map((item) => {
        const when = whenLabel(hass, item.date);
        return `<div class="vm-row"><div class="call"><span class="call-ico">${icon("mdi:voicemail")}</span><div class="call-main"><div class="call-name">${esc(when.day)} ${esc(when.time)}${item.read ? "" : `<span class="badge">${esc(t(hass, "unread"))}</span>`}</div><div class="muted">${esc(durationLabel(item.duration))}</div></div></div>
          ${item.id ? `<div class="action-row"><button class="action" data-listen="${esc(item.id)}">${esc(t(hass, "listenPhone"))}</button>${data.players[0] ? `<button class="action" data-play="${esc(item.id)}" data-player="${esc(data.players[0])}">${esc(t(hass, "listenPlayer"))}</button>` : ""}${item.read ? "" : `<button class="action" data-vm-read="${esc(item.id)}">${esc(t(hass, "markVmRead"))}</button>`}<button class="action danger" data-vm-delete="${esc(item.id)}">${esc(t(hass, "deleteVm"))}</button></div>` : ""}
          ${view.audioId === item.id && view.audioUrl ? `<audio controls src="${esc(view.audioUrl)}"></audio>` : ""}</div>`;
      }).join("") : `<div class="empty-mini">${icon("mdi:voicemail")}<p>${esc(t(hass, "noVoicemail"))}</p></div>`}
    </section>`;

    const home = `<section class="card"><div class="card-title">${badge("mdi:shield-home", alarmTone)} ${esc(t(hass, "alarm"))}</div>
      ${data.alarms.map((id) => {
        const st = stateOf(hass, id);
        return `<div class="alarm-state ${esc(st ? st.state : "")}">${esc(stateLabel(hass, st))}</div><div class="segment ${esc(st ? st.state : "")}">${[["alarm_arm_home", "armed_home"], ["alarm_arm_away", "armed_away"], ["alarm_disarm", "disarmed"]].map(([svc, label]) => `<button class="${st && st.state === label ? "active" : ""}" data-service="alarm_control_panel" data-svc="${svc}" data-entity="${esc(id)}">${esc(t(hass, label))}</button>`).join("")}</div>`;
      }).join("") || `<p class="muted">${esc(t(hass, "noHome"))}</p>`}
      <div class="card-title subhead">${icon("mdi:window-shutter")} ${esc(t(hass, "shutters"))}</div>
      <div class="tile-grid">${data.covers.map((id) => {
        const st = stateOf(hass, id);
        const closed = st && st.state === "closed";
        return `<div class="tile"><strong class="tile-name">${esc(displayName(hass, id))}</strong>${stateChip(closed ? t(hass, "closed") : stateLabel(hass, st), closed ? "ok" : "warn")}<div class="mini-actions"><button data-service="cover" data-svc="open_cover" data-entity="${esc(id)}">${icon("mdi:arrow-up")}</button><button data-service="cover" data-svc="stop_cover" data-entity="${esc(id)}">${icon("mdi:stop")}</button><button data-service="cover" data-svc="close_cover" data-entity="${esc(id)}">${icon("mdi:arrow-down")}</button></div></div>`;
      }).join("")}</div>
      <div class="card-title subhead">${icon("mdi:motion-sensor")} ${esc(t(hass, "detectors"))}</div>
      <div class="tile-grid compact">${data.detectors.map((id) => {
        const st = stateOf(hass, id);
        const open = st && st.state === "on";
        return `<button class="tile ${open ? "hot" : "cool"}" data-more="${esc(id)}"><strong class="tile-name">${esc(displayName(hass, id))}</strong>${stateChip(open ? t(hass, "stateOpen") : t(hass, "closed"), open ? "warn" : "ok")}</button>`;
      }).join("")}</div>
      <div class="card-title subhead">${icon("mdi:cctv")} ${esc(t(hass, "cameras"))}</div>
      <div class="tile-grid">${data.cameras.map((item) => {
        const st = stateOf(hass, item.id);
        const picture = st && st.attributes && st.attributes.entity_picture;
        const tone = !st || st.state === "unavailable" || st.state === "unknown" ? "bad" : "ok";
        return `<button class="tile camera" data-more="${esc(item.id)}">${picture ? `<img src="${esc(picture)}" alt="" />` : `<span class="cam-fallback">${icon("mdi:cctv")}</span>`}<strong class="tile-name">${esc(item.name)}</strong>${stateChip(stateLabel(hass, st), tone)}</button>`;
      }).join("")}</div>
    </section>`;

    const playerId = data.players.includes(view.playerId) ? view.playerId : (data.players[0] || "");
    const playerState = stateOf(hass, playerId);
    const playerAttrs = (playerState && playerState.attributes) || {};
    const volume = typeof playerAttrs.volume_level === "number" ? Math.round(playerAttrs.volume_level * 100) : null;
    const muted = playerAttrs.is_volume_muted === true;
    const artwork = playerArtwork(hass, playerState);
    const playing = playerState && !["off", "standby", "unavailable", "unknown"].includes(playerState.state);
    const powerMode = playerPowerMode(playerState);
    const powerLabel = !powerMode ? t(hass, "powerUnsupported") : (playing ? t(hass, "powerOn") : t(hass, "powerOff"));
    const powerBtn = playerId ? `<button type="button" class="player-power ${playing ? "on" : "off"}" data-power="${esc(playerId)}" aria-label="${esc(powerLabel)}" title="${esc(powerLabel)}" ${powerMode ? "" : "disabled"}>${icon("mdi:power")}</button>` : "";
    const programme = playing ? (playerAttrs.media_title || "") : "";
    const channel = playing ? (playerAttrs.media_channel || playerAttrs.source || "") : "";
    const artBlock = playerId ? `<div class="player-now${playing ? "" : " idle"}">
        ${artwork ? `<img class="player-artwork" src="${esc(artwork)}" alt="${esc(t(hass, "nowPlaying"))}">` : ""}
        <div class="player-art-ph" ${artwork ? "hidden" : ""}>${icon("mdi:television")}<span>${esc(playing ? t(hass, "noArtwork") : t(hass, "playerIdle"))}</span></div>
        ${playing ? `<div class="player-meta"><strong>${esc(programme || t(hass, "nowPlaying"))}</strong>${channel ? `<span class="muted">${esc(channel)}</span>` : ""}</div>` : ""}
      </div>` : "";
    const playerCard = `<section class="card player-card"><div class="card-title">${badge("mdi:television")} ${esc(t(hass, "player"))}</div>
      ${data.players.length > 1 ? `<div class="entry-tabs">${data.players.map((id) => `<button class="chip ${id === playerId ? "active" : ""}" data-player="${esc(id)}">${esc(displayName(hass, id))}</button>`).join("")}</div>` : ""}
      ${playerId ? `<div class="player-head"><div><strong>${esc(displayName(hass, playerId))}</strong><span class="muted"> · ${esc(stateLabel(hass, playerState))}${playerAttrs.source ? ` · ${esc(playerAttrs.source)}` : ""}</span></div>${powerBtn}</div>
        ${artBlock}
        ${volume !== null ? `<div class="player-volume"><span>${esc(t(hass, "volume"))}</span><input type="range" min="0" max="100" step="1" value="${volume}" data-volume="${esc(playerId)}" aria-label="${esc(t(hass, "volume"))}"><span>${volume} %</span><button type="button" class="action" data-mute="${esc(playerId)}">${esc(muted ? t(hass, "unmute") : t(hass, "mute"))}</button></div>` : ""}
        ${playerAppsHtml(hass, playerId)}
        <div class="transport"><button type="button" data-service="media_player" data-svc="media_previous_track" data-entity="${esc(playerId)}" aria-label="${esc(t(hass, "keyPrev"))}">${icon("mdi:skip-previous")}</button><button type="button" data-service="media_player" data-svc="media_play_pause" data-entity="${esc(playerId)}" aria-label="${esc(t(hass, "keyPlay"))}">${icon("mdi:play-pause")}</button><button type="button" data-service="media_player" data-svc="media_next_track" data-entity="${esc(playerId)}" aria-label="${esc(t(hass, "keyNext"))}">${icon("mdi:skip-next")}</button></div>` : `<div class="empty-mini">${icon("mdi:television-off")}<p>${esc(t(hass, "noPlayer"))}</p></div>`}
    </section>`;
    const remoteBtn = (code, label, iconName) => `<button type="button" class="remote-key" data-remote="${esc(code)}" data-player="${esc(playerId)}" aria-label="${esc(label)}">${icon(iconName)}<span>${esc(label)}</span></button>`;
    const remoteCard = playerId ? `<section class="card"><div class="card-title">${badge("mdi:remote")} ${esc(t(hass, "remote"))}</div>
      <div class="remote-power">${remoteBtn("power", t(hass, "keyPower"), "mdi:power")}</div>
      <div class="remote-pad">
        ${remoteBtn("home", t(hass, "keyHome"), "mdi:home")}
        ${remoteBtn("up", t(hass, "keyUp"), "mdi:chevron-up")}
        ${remoteBtn("back", t(hass, "keyBack"), "mdi:arrow-u-left-top")}
        ${remoteBtn("left", t(hass, "keyLeft"), "mdi:chevron-left")}
        ${remoteBtn("ok", t(hass, "keyOk"), "mdi:checkbox-blank-circle-outline")}
        ${remoteBtn("right", t(hass, "keyRight"), "mdi:chevron-right")}
        ${remoteBtn("prgm_dec", t(hass, "keyChDown"), "mdi:skip-previous")}
        ${remoteBtn("down", t(hass, "keyDown"), "mdi:chevron-down")}
        ${remoteBtn("prgm_inc", t(hass, "keyChUp"), "mdi:skip-next")}
        ${remoteBtn("vol_dec", t(hass, "keyVolDown"), "mdi:volume-minus")}
        ${remoteBtn("mute", t(hass, "keyMute"), "mdi:volume-off")}
        ${remoteBtn("vol_inc", t(hass, "keyVolUp"), "mdi:volume-plus")}
      </div>
      <div class="num-pad">${["1","2","3","4","5","6","7","8","9","0"].map((digit) => `<button type="button" class="remote-key" data-remote="${digit}" data-player="${esc(playerId)}" aria-label="${digit}"><span>${digit}</span></button>`).join("")}</div>
    </section>` : "";
    const tntHost = `<section class="card embed-card"><div class="tnt-host" data-tnt-host="1"><p class="muted tnt-fallback">${esc(t(hass, "tntMissing"))}</p></div></section>`;

    const actions = `<section class="card"><div class="card-title">${badge("mdi:lightning-bolt")} ${esc(t(hass, "actions"))}</div>
      <div class="action-group"><small>${esc(t(hass, "groupFreebox"))}</small><div class="action-row">${data.reboot ? `<button class="action danger" data-confirm="reboot" data-entity="${esc(data.reboot)}">${icon("mdi:restart")}<span>${esc(t(hass, "reboot"))}</span></button>` : ""}<button class="action" data-confirm="reload">${icon("mdi:reload")}<span>${esc(t(hass, "reload"))}</span></button></div></div>
      <div class="action-group"><small>${esc(t(hass, "groupWifi"))}</small><div class="action-row">${data.wifi ? `<button class="action ${wifi && wifi.state === "on" ? "on" : ""}" data-action="wifi" data-entity="${esc(data.wifi)}">${icon("mdi:wifi")}<span>${esc(wifi && wifi.state === "on" ? t(hass, "wifiStateOn") : t(hass, "wifiStateOff"))}</span></button>` : ""}</div></div>
      <div class="action-group"><small>${esc(t(hass, "groupPhone"))}</small><div class="action-row">${data.markRead ? `<button class="action" data-press="${esc(data.markRead)}">${icon("mdi:phone-check")}<span>${esc(t(hass, "markRead"))}</span></button>` : ""}${data.ringStart ? `<button class="action" data-press="${esc(data.ringStart)}">${icon("mdi:phone-ring")}<span>${esc(t(hass, "ringFxs"))}</span></button>` : ""}${data.ringStop ? `<button class="action" data-press="${esc(data.ringStop)}">${icon("mdi:phone-hangup")}<span>${esc(t(hass, "stopFxs"))}</span></button>` : ""}${data.dectStart ? `<button class="action" data-press="${esc(data.dectStart)}">${icon("mdi:phone-classic")}<span>${esc(t(hass, "dectRing"))}</span></button>` : ""}${data.dectStop ? `<button class="action" data-press="${esc(data.dectStop)}">${icon("mdi:phone-hangup")}<span>${esc(t(hass, "dectStop"))}</span></button>` : ""}</div></div>
    </section>`;

    const closedShutters = data.covers.filter((id) => stateOf(hass, id)?.state === "closed").length;
    const openDetectors = data.detectors.filter((id) => stateOf(hass, id)?.state === "on").length;
    const homeSummary = `<section class="card"><div class="card-title">${badge("mdi:shield-home", alarmTone)} ${esc(t(hass, "home"))}</div>
      ${data.alarms[0] ? `<div class="alarm-state ${esc(alarm ? alarm.state : "")}">${esc(stateLabel(hass, alarm))}</div><div class="segment ${esc(alarm ? alarm.state : "")}">${[["alarm_arm_home", "armed_home"], ["alarm_arm_away", "armed_away"], ["alarm_disarm", "disarmed"]].map(([svc, label]) => `<button class="${alarm && alarm.state === label ? "active" : ""}" data-service="alarm_control_panel" data-svc="${svc}" data-entity="${esc(data.alarms[0])}">${esc(t(hass, label))}</button>`).join("")}</div>` : `<p class="muted">${esc(t(hass, "noHome"))}</p>`}
      <div class="metric-grid"><div><small>${esc(t(hass, "shutters"))}</small><strong>${closedShutters}/${data.covers.length} ${esc(plural(hass, closedShutters, "shuttersClosedOne", "shuttersClosedMany"))}</strong></div><div><small>${esc(t(hass, "detectors"))}</small><strong>${openDetectors} ${esc(plural(hass, openDetectors, "detectorsAlertOne", "detectorsAlertMany"))}</strong></div></div>
    </section>`;
    const phoneSummary = `<section class="card"><div class="card-title">${badge("mdi:phone")} ${esc(t(hass, "recentCalls"))}</div>${view.callsError ? `<p class="muted">${esc(t(hass, "callsUnavailable"))}</p>` : renderCalls(hass, (view.calls || []).slice(0, 3))}</section>`;
    const lanCard = data.lanPorts.length ? `<section class="card"><div class="card-title">${badge("mdi:ethernet")} ${esc(t(hass, "lanPorts"))}</div>${data.lanPorts.map((id) => `<button class="line" data-more="${esc(id)}"><span>${esc(displayName(hass, id))}</span><strong>${esc(stateLabel(hass, stateOf(hass, id)))}</strong></button>`).join("")}</section>` : "";
    const batteryCard = data.batteries.length ? `<section class="card"><div class="card-title">${badge("mdi:battery")} ${esc(t(hass, "batteries"))}</div>${data.batteries.map((id) => `<button class="line" data-more="${esc(id)}"><span>${esc(displayName(hass, id))}</span><strong>${esc(stateOf(hass, id)?.state || "—")} %</strong></button>`).join("")}</section>` : "";
    const alertBlock = data.alerts.length ? `<section class="card"><div class="card-title">${badge("mdi:alert-outline", "warn")} ${esc(t(hass, "alertsTitle"))}</div>${data.alerts.map((item) => `<button class="alert ${item.severity}" data-more="${esc(item.id)}">${icon("mdi:alert-outline")}<span>${esc(item.title)}</span></button>`).join("")}</section>` : "";
    const sheetItem = data.devices.find((item) => item.id === view.sheetId);
    const sheet = sheetItem ? `<div class="modal"><div class="dialog card"><h2>${esc(sheetItem.name)}</h2>
      <div class="line"><span>${esc(t(hass, "vendor"))}</span><strong>${esc(sheetItem.vendor || "—")}</strong></div>
      <div class="line"><span>IP</span><strong>${esc(sheetItem.ip || "—")}</strong></div>
      <div class="line"><span>${esc(t(hass, "mac"))}</span><strong>${esc(sheetItem.mac || "—")}</strong></div>
      <div class="line"><span>${esc(t(hass, "signal"))}</span><strong>${esc(sheetItem.signal ?? "—")}</strong></div>
      <div class="line"><span>${esc(t(hass, "lastSeen"))}</span><strong>${esc(sheetItem.lastSeen || "—")}</strong></div>
      <div class="action-row"><button class="action" data-more="${esc(sheetItem.id)}">${esc(t(hass, "moreInfo"))}</button><button class="action" data-action="sheet-close">${esc(t(hass, "closeSheet"))}</button></div>
    </div></div>` : "";
    const pages = {
      box: renderBoxPage(hass, data, view),
      overview: `${kpis}${alertBlock}<div class="overview-grid">${chartCard}${homeSummary}${phoneSummary}${devices}${actions}</div>`,
      network: `<section class="card embed-card"><div data-server-host="1"></div></section>${lanCard}${repeaters}`,
      devices,
      wifi: `${wifiCard}${repeaters}`,
      phone: `${phoneActions}${phone}`,
      home: `${home}${batteryCard}`,
      tv: `${tntHost}${playerCard}${remoteCard}`,
    };
    const dialog = view.confirm ? `<div class="modal"><div class="dialog card"><h2>${esc(t(hass, "confirmTitle"))}</h2><p>${esc(t(hass, view.confirm === "reboot" ? "confirmReboot" : view.confirm === "reload" ? "confirmReload" : "confirmWifiOff"))}</p><div class="action-row"><button class="action danger" data-action="confirm-yes">${esc(t(hass, "confirm"))}</button><button class="action" data-action="confirm-no">${esc(t(hass, "cancel"))}</button></div></div></div>` : "";
    return `<div class="shell ${narrow ? "narrow" : ""}">
      <header class="topbar">${narrow ? `<button class="icon-btn" data-action="menu" aria-label="${esc(t(hass, "menu"))}">${icon("mdi:menu")}</button>` : ""}<div class="brand"><span class="brand-icon">${icon("mdi:router-wireless")}</span><div><h1>${esc(title)}</h1><p class="sub">${esc([data.model, fmtUptime(hass, stateOf(hass, data.uptime))].filter((part) => part && part !== "—").join(" · ") || t(hass, "subtitle"))}</p></div></div><span class="live-pill ${data.connected ? "on" : "off"}"><i></i>${esc(data.connected ? t(hass, "chipOnline") : t(hass, "chipOffline"))}</span></header>
      ${entries}<div class="layout">${narrow ? "" : nav}<main>${pages[page]}</main></div>${narrow ? nav : ""}${dialog}${sheet}
    </div>`;
  }

  const PANEL_CSS = `
    :host { display:block; min-height:100%; background:var(--primary-background-color,#f4f6f8); color:var(--primary-text-color,#142033); font-family:var(--paper-font-body1_-_font-family, var(--ha-font-family-body, Roboto, system-ui, sans-serif)); }
    button, input { font-family:inherit; }
    ha-icon { --mdc-icon-size:20px; width:20px; height:20px; display:inline-flex; vertical-align:middle; color:inherit; }
    .ico { width:32px; height:32px; border-radius:10px; display:inline-grid; place-items:center; background:color-mix(in srgb, var(--primary-color,#e11d2e) 12%, transparent); color:var(--primary-color,#e11d2e); flex:none; }
    .ico.on, .ico.ok { background:color-mix(in srgb, var(--success-color,#16a34a) 16%, transparent); color:var(--success-color,#16a34a); }
    .ico.warn { background:color-mix(in srgb, var(--warning-color,#d97706) 16%, transparent); color:var(--warning-color,#d97706); }
    .ico.bad { background:color-mix(in srgb, var(--error-color,#dc2626) 16%, transparent); color:var(--error-color,#dc2626); }
    .shell { max-width:1180px; margin:0 auto; padding: calc(12px + env(safe-area-inset-top)) 12px calc(84px + env(safe-area-inset-bottom)); box-sizing:border-box; }
    .topbar { position:sticky; top:0; z-index:3; display:flex; align-items:center; gap:10px; padding:8px 0 12px; background:var(--primary-background-color,#f4f6f8); }
    .brand { display:flex; align-items:center; gap:12px; flex:1; min-width:0; }
    .brand-icon { width:44px; height:44px; border-radius:14px; display:grid; place-items:center; background:linear-gradient(135deg, #ff7043, #e11d2e); color:#fff; box-shadow:0 6px 16px rgba(225,29,46,.22); }
    .brand-icon ha-icon { --mdc-icon-size:24px; width:24px; height:24px; color:#fff; }
    h1 { margin:0; font-size:22px; font-weight:700; letter-spacing:-0.02em; line-height:1.2; } h2 { margin:8px 0; }
    .sub,.muted,small { color:var(--secondary-text-color,#64748b); } .sub { margin:2px 0 0; font-size:12.5px; }
    .live-pill { display:inline-flex; align-items:center; gap:8px; padding:6px 12px; border-radius:999px; font-size:13px; font-weight:600; background:var(--card-background-color,#fff); border:1px solid var(--divider-color,rgba(128,128,128,.2)); }
    .live-pill i { width:8px; height:8px; border-radius:50%; background:var(--success-color,#16a34a); }
    .live-pill.off i { background:var(--error-color,#dc2626); }
    .layout { display:grid; grid-template-columns: 188px minmax(0,1fr); gap:14px; align-items:start; }
    main { display:flex; flex-direction:column; gap:12px; min-width:0; }
    .nav { display:flex; flex-direction:column; gap:6px; position:sticky; top:64px; }
    .nav-btn, .chip, .action, .text-btn, .icon-btn, .segment button, .mini-actions button { cursor:pointer; color:inherit; }
    .nav-btn { display:flex; align-items:center; gap:8px; border:0; background:transparent; padding:10px 12px; border-radius:12px; text-align:left; font-weight:650; }
    .nav-btn.active { background:var(--card-background-color,#fff); box-shadow:var(--ha-card-box-shadow,0 2px 8px rgba(15,23,42,.06)); color:var(--primary-color,#e11d2e); }
    .kpi-grid, .metric-grid, .tile-grid, .device-grid { display:grid; gap:10px; }
    .kpi-grid { grid-template-columns:repeat(5,minmax(0,1fr)); margin-bottom:12px; align-items:stretch; }
    .kpi, .card, .tile, .device { background:var(--card-background-color,#fff); border:1px solid var(--divider-color,rgba(128,128,128,.16)); border-radius:16px; }
    .kpi, .card { padding:16px 18px; box-shadow:var(--ha-card-box-shadow,0 2px 8px rgba(15,23,42,.05)); }
    .kpi { min-height:118px; display:flex; flex-direction:column; }
    .card { margin-bottom:0; } .card-title { display:flex; align-items:center; gap:8px; font-size:14px; font-weight:700; margin-bottom:12px; }
    .kpi-label { font-size:12px; font-weight:600; text-transform:uppercase; letter-spacing:.04em; color:var(--secondary-text-color,#64748b); }
    .kpi-value { font-size:26px; font-weight:800; margin:6px 0 2px; letter-spacing:-0.02em; line-height:1.15; }
    .kpi-sub { font-size:12px; color:var(--secondary-text-color,#64748b); margin-top:auto; display:flex; align-items:center; gap:4px; }
    .kpi.ok { border-left:4px solid var(--success-color,#16a34a); } .kpi.warn { border-left:4px solid var(--warning-color,#d97706); } .kpi.bad { border-left:4px solid var(--error-color,#dc2626); }
    .overview-grid { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:12px; }
    .span-2 { grid-column:1 / -1; }
    .chart-wrap { position:relative; }
    .legend { display:flex; gap:14px; margin-bottom:6px; font-size:12px; font-weight:600; color:var(--secondary-text-color,#64748b); }
    .legend span { display:inline-flex; align-items:center; gap:6px; }
    .swatch { width:10px; height:10px; border-radius:50%; display:inline-block; } .swatch.down { background:var(--primary-color,#e11d2e); } .swatch.up { background:var(--success-color,#16a34a); }
    .chart { width:100%; height:188px; display:block; } .chart text { fill:var(--secondary-text-color,#64748b); font-size:11px; font-family:inherit; } .chart .grid { stroke:var(--divider-color,rgba(128,128,128,.18)); }
    .chart .hover-line { stroke:var(--secondary-text-color,#64748b); stroke-dasharray:3 3; }
    .chart .hover-line[hidden] { display:none; }
    .metric-grid > div { display:flex; flex-direction:column; gap:4px; padding:8px 0; }
    .metric-grid strong { font-size:16px; }
    .device small { overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
    .player { align-items:flex-start; flex-wrap:wrap; }
    .player p { margin:4px 0 0; }
    .chart-tip { position:absolute; pointer-events:none; background:var(--card-background-color,#fff); color:var(--primary-text-color,#142033); border:1px solid var(--divider-color,rgba(128,128,128,.2)); border-radius:10px; padding:6px 8px; font-size:12px; box-shadow:var(--ha-card-box-shadow,0 2px 8px rgba(15,23,42,.08)); }
    .spark { width:120px; height:36px; display:block; margin:4px 0; }
    .metric-grid, .tile-grid { grid-template-columns:repeat(2,minmax(0,1fr)); } .device-grid { grid-template-columns:repeat(2,minmax(0,1fr)); margin-top:10px; }
    .tile, .device { padding:12px; text-align:left; } .tile { display:flex; flex-direction:column; align-items:flex-start; gap:6px; min-width:0; } .tile.hot { border-color:var(--warning-color,#d97706); } .tile.cool { border-color:var(--success-color,#16a34a); }
    .tile-name { display:block; width:100%; font-weight:700; line-height:1.3; white-space:normal; overflow-wrap:anywhere; }
    .state-chip { display:inline-flex; align-items:center; max-width:100%; padding:2px 8px; border-radius:999px; font-size:11px; font-weight:700; line-height:1.4; background:var(--secondary-background-color,#eef2f6); color:var(--secondary-text-color,#64748b); }
    .state-chip.ok { background:color-mix(in srgb, var(--success-color,#16a34a) 16%, transparent); color:var(--success-color,#16a34a); }
    .state-chip.warn { background:color-mix(in srgb, var(--warning-color,#d97706) 18%, transparent); color:var(--warning-color,#d97706); }
    .state-chip.bad { background:color-mix(in srgb, var(--error-color,#dc2626) 16%, transparent); color:var(--error-color,#dc2626); }
    .device { display:grid; grid-template-columns:32px 1fr; gap:2px 10px; align-items:center; } .device small { grid-column:2; } .device-name { font-weight:700; }
    .dot { width:8px; height:8px; border-radius:50%; background:var(--secondary-text-color,#94a3b8); margin-top:6px; } .dot.on, .device.on .dot { background:var(--success-color,#16a34a); }
    .search { width:100%; box-sizing:border-box; border-radius:12px; border:1px solid var(--divider-color,rgba(128,128,128,.2)); background:var(--secondary-background-color,#eef2f6); color:inherit; padding:10px 12px; }
    .call { display:flex; align-items:center; gap:10px; padding:10px 0; border-top:1px solid var(--divider-color,rgba(128,128,128,.12)); }
    .call-ico { width:36px; height:36px; border-radius:12px; display:grid; place-items:center; background:var(--secondary-background-color,#eef2f6); flex:none; }
    .call.missed .call-ico { color:var(--error-color,#dc2626); } .call.outgoing .call-ico { color:var(--info-color,#0284c7); } .call.accepted .call-ico { color:var(--success-color,#16a34a); }
    .call-main { flex:1; min-width:0; } .call-name { font-weight:700; display:flex; gap:6px; align-items:center; flex-wrap:wrap; }
    .badge, .chip { font-size:11px; font-weight:700; padding:2px 7px; border-radius:999px; background:var(--secondary-background-color,#eef2f6); }
    .badge { background:color-mix(in srgb, var(--error-color,#dc2626) 16%, transparent); color:var(--error-color,#dc2626); }
    .day-head { margin-top:8px; font-size:12px; font-weight:750; color:var(--secondary-text-color,#64748b); }
    .subhead { margin-top:14px; } .line, .player, .card-head { display:flex; justify-content:space-between; gap:10px; align-items:center; }
    .line { padding:8px 0; border-top:1px solid var(--divider-color,rgba(128,128,128,.12)); }
    button.line { width:100%; border-left:0; border-right:0; border-bottom:0; background:transparent; color:inherit; font:inherit; cursor:pointer; }
    .segment { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:6px; margin:10px 0; }
    .segment button, .action, .chip { border:1px solid var(--divider-color,rgba(128,128,128,.2)); background:transparent; border-radius:12px; padding:10px 8px; font-weight:700; }
    .segment button.active, .chip.active { background:var(--primary-color,#e11d2e); color:#fff; border-color:transparent; }
    .segment.disarmed button.active { background:var(--success-color,#16a34a); }
    .segment.triggered button.active { background:var(--error-color,#dc2626); }
    .alarm-state.disarmed { color:var(--success-color,#16a34a); } .alarm-state.triggered { color:var(--error-color,#dc2626); } .alarm-state.armed_home, .alarm-state.armed_away { color:var(--warning-color,#d97706); }
    .alarm-state { font-size:22px; font-weight:800; }
    .mini-actions, .action-row, .remote { display:flex; gap:6px; flex-wrap:wrap; }
    .mini-actions button, .icon-btn { width:36px; height:36px; border-radius:10px; border:1px solid var(--divider-color,rgba(128,128,128,.2)); background:var(--card-background-color,#fff); display:grid; place-items:center; }
    .action { display:inline-flex; align-items:center; gap:6px; } .action.danger { color:var(--error-color,#dc2626); border-color:var(--error-color,#dc2626); }
    .action-group { margin-top:10px; } .action-group small { display:block; margin-bottom:6px; font-weight:700; }
    .toggle { width:46px; height:26px; border:0; border-radius:999px; background:var(--divider-color,#cbd5e1); padding:3px; } .toggle span { display:block; width:20px; height:20px; border-radius:50%; background:#fff; } .toggle.on { background:var(--primary-color,#e11d2e); } .toggle.on span { transform:translateX(20px); }
    .camera img, .cam-fallback { width:100%; height:92px; object-fit:cover; border-radius:12px; background:var(--secondary-background-color,#eef2f6); display:grid; place-items:center; }
    .alerts { display:flex; flex-direction:column; gap:8px; margin-bottom:12px; } .alert { display:flex; gap:8px; align-items:center; border:0; border-radius:12px; padding:10px 12px; text-align:left; }
    .alert.error { background:color-mix(in srgb, var(--error-color,#dc2626) 14%, transparent); } .alert.warn { background:color-mix(in srgb, var(--warning-color,#d97706) 16%, transparent); }
    .empty, .empty-mini { text-align:center; padding:18px 8px; } .skeleton { height:140px; border-radius:12px; background:linear-gradient(90deg, var(--secondary-background-color,#eef2f6), var(--card-background-color,#fff), var(--secondary-background-color,#eef2f6)); }
    .modal { position:fixed; inset:0; background:rgba(15,23,42,.45); display:grid; place-items:center; padding:16px; z-index:5; } .dialog { width:min(420px,100%); }
    .text-btn { margin-top:10px; border:0; background:transparent; color:var(--primary-color,#e11d2e); font-weight:700; }
    .narrow .layout, .narrow .overview-grid { grid-template-columns:1fr; } .narrow .span-2 { grid-column:auto; } .narrow .kpi-grid, .narrow .metric-grid, .narrow .tile-grid, .narrow .device-grid { grid-template-columns:1fr 1fr; } .narrow .kpi-value { font-size:20px; }
    .narrow .nav { position:fixed; left:0; right:0; top:auto; bottom:0; height:auto; z-index:4; flex-direction:row; overflow:hidden; gap:0; padding:4px 2px calc(4px + env(safe-area-inset-bottom)); background:var(--card-background-color,#fff); border-top:1px solid var(--divider-color,rgba(128,128,128,.16)); }
    .narrow .nav-btn { flex:1 1 0; min-width:0; flex-direction:column; gap:1px; font-size:9px; padding:4px 1px; }
    .narrow .nav-btn { color:var(--secondary-text-color,#64748b); }
    .narrow .nav-btn.active { color:var(--primary-color,#e11d2e); }
    .narrow .nav-btn span { display:block; max-width:100%; font-size:8px; line-height:1.05; white-space:normal; text-align:center; }
    .narrow .nav-btn .ico { width:26px; height:26px; border-radius:8px; }
    .chip-row { display:flex; flex-wrap:wrap; gap:6px; margin-top:8px; }
    .device-name { white-space:normal; display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; overflow:hidden; line-height:1.25; }
    .action.on { border-color:var(--success-color,#16a34a); color:var(--success-color,#16a34a); }
    [data-server-host], [data-tnt-host] { display:block; }
    .player-head { display:flex; align-items:center; justify-content:space-between; gap:8px; font-size:16px; margin-bottom:8px; }
    .player-head > div { min-width:0; }
    .player-power { width:40px; height:40px; flex:none; border-radius:12px; border:1px solid var(--divider-color,rgba(128,128,128,.2)); background:var(--card-background-color,#fff); color:var(--secondary-text-color,#6b7280); display:grid; place-items:center; cursor:pointer; }
    .player-power.on { color:var(--success-color,#16a34a); border-color:color-mix(in srgb, var(--success-color,#16a34a) 45%, transparent); background:color-mix(in srgb, var(--success-color,#16a34a) 12%, transparent); }
    .player-power:disabled { opacity:.45; cursor:not-allowed; }
    .player-power ha-icon { width:22px; height:22px; }
    .player-now { display:grid; grid-template-columns:minmax(0, 42%) minmax(0, 1fr); gap:12px; align-items:center; margin:8px 0 4px; }
    .player-now.idle { grid-template-columns:1fr; }
    .player-artwork { display:block; width:100%; aspect-ratio:16/9; object-fit:contain; border-radius:12px; background:var(--secondary-background-color,#f4f4f5); }
    .player-artwork[hidden] { display:none; }
    .player-art-ph { display:flex; flex-direction:column; align-items:center; justify-content:center; gap:6px; min-height:84px; border-radius:12px; background:var(--secondary-background-color,#f4f4f5); color:var(--secondary-text-color,#6b7280); font-size:12px; text-align:center; padding:8px; }
    .player-art-ph[hidden] { display:none; }
    .player-art-ph ha-icon { width:28px; height:28px; }
    .player-meta { display:flex; flex-direction:column; gap:4px; min-width:0; }
    .player-meta strong { font-size:15px; line-height:1.3; overflow-wrap:anywhere; }
    .narrow .player-now { grid-template-columns:1fr; }
    .narrow .player-artwork, .narrow .player-art-ph { max-height:180px; }
    .player-volume { display:flex; align-items:center; gap:8px; margin:8px 0; }
    .player-volume input { flex:1; min-width:0; }
    .apps { display:grid; grid-template-columns:repeat(4, minmax(0, 1fr)); gap:8px; margin:10px 0; }
    .app { width:auto; height:auto; min-width:0; border:1px solid var(--divider-color,rgba(128,128,128,.18)); border-radius:14px; background:var(--card-background-color,#fff); color:inherit; font-weight:700; font-size:12px; cursor:pointer; display:flex; flex-direction:column; align-items:center; gap:4px; padding:8px 4px 6px; }
    .app-logo { width:42px; height:42px; border-radius:12px; display:grid; place-items:center; overflow:hidden; color:var(--primary-text-color,#142033); }
    .app-logo-img, .app-logo-svg { width:30px; height:30px; object-fit:contain; display:block; }
    .app-logo ha-icon { width:22px; height:22px; }
    .app-logo-img[hidden], .app-fallback[hidden] { display:none; }
    .app-fallback { font-size:9px; font-weight:800; line-height:1.1; text-align:center; color:#fff; padding:0 3px; }
    .app-name { font-size:10px; line-height:1.15; text-align:center; max-width:100%; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
    .narrow .apps { grid-template-columns:repeat(4, minmax(0, 1fr)); }
    .transport { display:flex; justify-content:center; gap:16px; }
    .transport button, .remote-key { border:1px solid var(--divider-color,rgba(128,128,128,.2)); background:var(--card-background-color,#fff); color:inherit; border-radius:12px; cursor:pointer; }
    .transport button { width:44px; height:44px; display:grid; place-items:center; }
    .remote-power { margin-bottom:8px; }
    .remote-power .remote-key { width:100%; }
    .remote-pad { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:8px; }
    .remote-key { min-height:52px; display:flex; flex-direction:column; align-items:center; justify-content:center; gap:2px; font-size:11px; font-weight:700; padding:6px 2px; }
    .num-pad { display:grid; grid-template-columns:repeat(5,minmax(0,1fr)); gap:8px; margin-top:8px; }
    .tnt-host { max-width:100%; overflow-x:auto; } .tnt-host homexa-tnt-card, .tnt-host ha-card, [data-server-host] ha-card, [data-server-host] .card { display:block; max-width:100%; }
    .embed-card { padding:8px; overflow:hidden; }
    .vm-row { padding:8px 0; border-top:1px solid var(--divider-color,rgba(128,128,128,.12)); }
    .vm-row audio { width:100%; margin-top:8px; }
    @media (max-width: 1100px) { .kpi-grid { grid-template-columns:repeat(3,minmax(0,1fr)); } }
    @media (max-width: 860px) { .layout, .overview-grid { grid-template-columns:1fr; } .span-2 { grid-column:auto; } .kpi-grid { grid-template-columns:1fr 1fr; } }
    @media (max-width: 420px) { .kpi-value { font-size:18px; } .shell { padding-left:10px; padding-right:10px; } }
    .box-hero { background:linear-gradient(180deg, #10141b 0%, #1a212c 100%); color:#f8fafc; border-radius:20px; padding:14px; border:1px solid rgba(255,255,255,.08); box-shadow:0 16px 40px rgba(15,23,42,.28); }
    .box-hero-head { display:flex; justify-content:space-between; gap:10px; align-items:flex-start; }
    .box-hero h2 { margin:2px 0 0; font-size:22px; color:#fff; }
    .box-kicker, .box-note { margin:0; color:#94a3b8; font-size:12px; }
    .box-hero .live-pill { background:rgba(255,255,255,.06); color:#e2e8f0; border-color:rgba(255,255,255,.12); }
    .box-stage { position:relative; min-height:560px; margin-top:4px; }
    .box-svg { width:100%; max-width:390px; display:block; margin:0 auto; }
    .callout { position:absolute; min-width:86px; max-width:108px; border:1px solid rgba(255,255,255,.18); background:rgba(15,23,42,.62); backdrop-filter:blur(10px); color:#f8fafc; border-radius:12px; padding:6px 8px; text-align:left; cursor:pointer; box-shadow:0 8px 20px rgba(0,0,0,.22); }
    .callout small { display:block; color:#cbd5e1; font-size:10px; font-weight:700; text-transform:uppercase; letter-spacing:.04em; }
    .callout strong { display:block; font-size:12px; margin-top:2px; }
    .callout-wifi { left:0; top:8%; } .callout-cpu { right:0; top:22%; }
    .callout-fan { left:0; top:48%; } .callout-eth { right:0; top:74%; }
    .callout-media { left:0; bottom:6%; } .callout-sys { right:0; bottom:2%; }
    .temp-row { width:100%; display:grid; grid-template-columns:1fr auto; gap:4px 10px; align-items:center; border:0; border-top:1px solid var(--divider-color,rgba(128,128,128,.12)); background:transparent; color:inherit; padding:10px 0; text-align:left; cursor:pointer; }
    .temp-row .spark { grid-column:1 / -1; width:100%; height:28px; }
    .status-row { display:grid; grid-template-columns:repeat(5,minmax(0,1fr)); gap:8px; }
    .status-tile { background:var(--card-background-color,#fff); border:1px solid var(--divider-color,rgba(128,128,128,.16)); border-radius:14px; padding:10px; display:flex; flex-direction:column; gap:4px; }
    .status-tile small { font-size:11px; font-weight:700; text-transform:uppercase; letter-spacing:.04em; }
    .status-tile strong { font-size:16px; }
    .status-tile span { font-size:12px; color:var(--secondary-text-color,#64748b); }
    .status-tile.ok { border-left:4px solid var(--success-color,#16a34a); } .status-tile.ok strong { color:var(--success-color,#16a34a); }
    .status-tile.bad { border-left:4px solid var(--error-color,#dc2626); } .status-tile.bad strong { color:var(--error-color,#dc2626); }
    .narrow .box-stage { min-height:560px; display:block; }
    .narrow .callout { position:absolute; max-width:96px; min-width:78px; padding:5px 6px; }
    .narrow .box-svg { width:100%; }
    .hero-toggle { display:flex; gap:6px; margin-top:8px; }
    .box-stage.photo { min-height:0; position:relative; overflow:visible; }
    .box-photo { width:100%; height:auto; object-fit:contain; display:block; border-radius:16px; background:#07111f; }
    .leaders { position:absolute; inset:0; width:100%; height:100%; pointer-events:none; }
    .box-stage.photo .callout { top:auto; right:auto; bottom:auto; left:auto; max-width:104px; height:auto; }
    .narrow .box-stage.photo { min-height:0; }
    .narrow .box-hero { padding:12px; }
    .narrow .box-hero h2 { font-size:20px; }
    .narrow .status-row { grid-template-columns:1fr 1fr; }
    .narrow .nav-btn span { font-size:7.5px; }
  `;

  class FreeboxHomexaPanel extends HTMLElement {
    constructor() {
      super();
      this._hass = null; this._narrow = false; this._panel = null; this._entryId = "";
      this._page = "overview"; this._heroView = "server"; this._query = ""; this._showOffline = false; this._confirm = ""; this._confirmEntity = "";
      this._historyDown = []; this._historyUp = []; this._calls = []; this._callsError = false; this._loading = true;
      this._historyKey = ""; this._callsKey = ""; this._tempHistory = {}; this._tempKey = "";
      this.attachShadow({ mode: "open" });
      this._styleEl = document.createElement("style");
      this._styleEl.textContent = PANEL_CSS;
      this._rootEl = document.createElement("div");
      this.shadowRoot.append(this._styleEl, this._rootEl);
      this._playerId = "";
      this._tntCard = null;
      this._serverCard = null;
      this._sortKey = "name";
      this._linkFilter = "";
      this._sheetId = "";
      this._audioId = "";
      this._audioUrl = "";
      this._rootEl.addEventListener("click", (ev) => this._onClick(ev));
      this._rootEl.addEventListener("input", (ev) => this._onInput(ev));
      this._rootEl.addEventListener("change", (ev) => this._onChange(ev));
    }
    set hass(value) { this._hass = value; this._render(); this._refreshRemote(); }
    set narrow(value) { this._narrow = Boolean(value); this._render(); }
    set panel(value) { this._panel = value; this._render(); }
    _title() { return (this._panel && (this._panel.title || this._panel.config?.title)) || "Freebox Homexa"; }
    _onInput(ev) {
      if (!ev.target || ev.target.dataset.search !== "1") return;
      this._query = ev.target.value || "";
      this._render();
      const again = this._rootEl.querySelector("[data-search]");
      if (again) { again.focus(); again.setSelectionRange(again.value.length, again.value.length); }
    }
    _onClick(ev) {
      const btn = ev.target && ev.target.closest ? ev.target.closest("button") : null;
      if (!btn) return;
      if (btn.dataset.action === "menu") { this.dispatchEvent(new CustomEvent("hass-toggle-menu", { bubbles: true, composed: true })); return; }
      if (btn.dataset.page) { this._page = btn.dataset.page; this._sheetId = ""; this._render(); this._refreshRemote(); return; }
      if (btn.dataset.hero) { this._heroView = btn.dataset.hero === "player" ? "player" : "server"; this._render(); return; }
      if (btn.dataset.link !== undefined) { this._linkFilter = btn.dataset.link; this._render(); return; }
      if (btn.dataset.sort) { this._sortKey = btn.dataset.sort; this._render(); return; }
      if (btn.dataset.sheet) { this._sheetId = btn.dataset.sheet; this._render(); return; }
      if (btn.dataset.action === "sheet-close") { this._sheetId = ""; this._render(); return; }
      if (btn.dataset.play && btn.dataset.player && this._hass && this._hass.callService) { this._hass.callService(DOMAIN, "play_voicemail", { id: btn.dataset.play, entity_id: btn.dataset.player }); return; }
      if (btn.dataset.player && !btn.dataset.remote) { this._playerId = btn.dataset.player; this._render(); return; }
      if (btn.dataset.entry) { this._entryId = btn.dataset.entry; this._historyKey = ""; this._callsKey = ""; this._tempKey = ""; this._render(); this._refreshRemote(); return; }
      if (btn.dataset.action === "offline") { this._showOffline = !this._showOffline; this._render(); return; }
      if (btn.dataset.more) { this.dispatchEvent(new CustomEvent("hass-more-info", { bubbles: true, composed: true, detail: { entityId: btn.dataset.more } })); return; }
      if (btn.dataset.confirm) { this._confirm = btn.dataset.confirm; this._confirmEntity = btn.dataset.entity || ""; this._render(); return; }
      if (btn.dataset.action === "confirm-no") { this._confirm = ""; this._render(); return; }
      if (btn.dataset.action === "confirm-yes") { this._runConfirm(); return; }
      if (!this._hass || !this._hass.callService) return;
      if (btn.dataset.listen) { this._listenVoicemail(btn.dataset.listen); return; }
      if (btn.dataset.vmRead) { this._hass.callService(DOMAIN, "mark_voicemail_read", { id: btn.dataset.vmRead }); return; }
      if (btn.dataset.vmDelete) { this._hass.callService(DOMAIN, "delete_voicemail", { id: btn.dataset.vmDelete }); return; }
      if (btn.dataset.action === "wifi" && btn.dataset.entity) {
        const st = stateOf(this._hass, btn.dataset.entity);
        if (st && st.state === "on") { this._confirm = "wifi"; this._confirmEntity = btn.dataset.entity; this._render(); return; }
        this._hass.callService("switch", "turn_on", { entity_id: btn.dataset.entity });
        return;
      }
      if (btn.dataset.press) { this._hass.callService("button", "press", { entity_id: btn.dataset.press }); return; }
      if (btn.dataset.service && btn.dataset.svc && btn.dataset.entity) { this._hass.callService(btn.dataset.service, btn.dataset.svc, { entity_id: btn.dataset.entity }); return; }
      if (btn.dataset.appUrl && btn.dataset.entity && PLAYER_APP_URLS.has(btn.dataset.appUrl)) {
        this._hass.callService("media_player", "play_media", { entity_id: btn.dataset.entity, media_content_type: "url", media_content_id: btn.dataset.appUrl });
        return;
      }
      if (btn.dataset.mute) {
        const st = stateOf(this._hass, btn.dataset.mute);
        const muted = st && st.attributes && st.attributes.is_volume_muted === true;
        this._hass.callService("media_player", "volume_mute", { entity_id: btn.dataset.mute, is_volume_muted: !muted });
        return;
      }
      if (btn.dataset.power) { this._togglePower(btn.dataset.power); return; }
      if (btn.dataset.remote && btn.dataset.player) this._sendRemote(btn.dataset.player, btn.dataset.remote);
    }
    _onChange(ev) {
      const input = ev.target;
      if (!input || !input.dataset || !input.dataset.volume || !this._hass || !this._hass.callService) return;
      const value = Number(input.value);
      if (!Number.isFinite(value)) return;
      this._hass.callService("media_player", "volume_set", { entity_id: input.dataset.volume, volume_level: value / 100 });
    }
    async _listenVoicemail(id) {
      if (!this._hass || typeof this._hass.callWS !== "function") return;
      try {
        const res = await this._hass.callWS({ type: "freebox_homexa/voicemails", action: "audio_url", message_id: id, codec: "mp3" });
        this._audioId = id;
        this._audioUrl = res && typeof res.url === "string" ? res.url : "";
      } catch (err) {
        this._audioId = "";
        this._audioUrl = "";
      }
      this._render();
    }
    _togglePower(playerId) {
      if (!this._hass || !this._hass.callService) return;
      const st = stateOf(this._hass, playerId);
      const mode = playerPowerMode(st);
      if (!mode) return;
      if (mode === "media") {
        const off = !st || ["off", "standby"].includes(st.state);
        this._hass.callService("media_player", off ? "turn_on" : "turn_off", { entity_id: playerId });
        return;
      }
      this._sendRemote(playerId, "power");
    }
    _sendRemote(playerId, code) {
      if (!this._hass || !this._hass.callService) return;
      const data = discoverPanelData(this._hass, this._entryId);
      const deviceId = registry(this._hass, playerId).device_id;
      const buttonId = data.remotes.find((id) => registry(this._hass, id).translation_key === `remote_key_${code}` && (!deviceId || registry(this._hass, id).device_id === deviceId));
      if (buttonId) { this._hass.callService("button", "press", { entity_id: buttonId }); return; }
      const playerIdNum = stateOf(this._hass, playerId)?.attributes?.player_id;
      const payload = { code };
      if (playerIdNum !== undefined && playerIdNum !== null) payload.player_id = playerIdNum;
      this._hass.callService(DOMAIN, "remote", payload);
    }
    _favoriteChannels() {
      try {
        const raw = localStorage.getItem("freebox_homexa_panel_favorites");
        const parsed = raw ? JSON.parse(raw) : null;
        if (Array.isArray(parsed) && parsed.length) return parsed;
      } catch (err) { /* stockage local indisponible */ }
      return ["TF1.fr", "France2.fr"];
    }
    _loadCard(file, flag) {
      if (document.querySelector(`script[data-${flag}]`)) return;
      const script = document.createElement("script");
      script.src = `/freebox_homexa/${file}`;
      script.setAttribute(`data-${flag}`, "1");
      script.addEventListener("load", () => this._render());
      document.head.appendChild(script);
    }
    _ensureCards() {
      if (!customElements.get("freebox-server-card")) this._loadCard("freebox-server-card.js", "homexaServer");
      if (customElements.get("homexa-tnt-card")) return;
      if (document.querySelector("script[data-homexa-tnt]")) return;
      const script = document.createElement("script");
      script.src = "/freebox_homexa/homexa-tnt-card.js";
      script.dataset.homexaTnt = "1";
      script.addEventListener("load", () => this._render());
      document.head.appendChild(script);
      if (!customElements.get("homexa-pvr-card") && !document.querySelector("script[data-homexa-pvr]")) {
        const pvr = document.createElement("script");
        pvr.src = "/freebox_homexa/homexa-pvr-card.js";
        pvr.dataset.homexaPvr = "1";
        document.head.appendChild(pvr);
      }
    }
    _mountTnt() {
      const host = this._rootEl.querySelector("[data-tnt-host]");
      if (!host || !this._hass) return;
      this._ensureCards();
      if (!customElements.get("homexa-tnt-card")) return;
      if (!this._tntCard) {
        this._tntCard = document.createElement("homexa-tnt-card");
        this._tntCard.setConfig({ carousel: true, columns: 2, favorite_channels: this._favoriteChannels(), show_recordings: true, media_player: this._playerId || "" });
        this._tntCard.addEventListener("config-changed", (ev) => {
          const favs = ev.detail && ev.detail.config && ev.detail.config.favorite_channels;
          if (!Array.isArray(favs)) return;
          try { localStorage.setItem("freebox_homexa_panel_favorites", JSON.stringify(favs)); } catch (err) { /* ignore */ }
        });
      }
      if (this._tntCard.parentNode !== host) {
        host.textContent = "";
        host.appendChild(this._tntCard);
      }
      this._flattenEmbed(this._tntCard);
      this._tntCard.hass = this._hass;
    }
    _flattenEmbed(card) {
      if (!card || !card.shadowRoot || card.shadowRoot.querySelector("style[data-panel-embed]")) return;
      const style = document.createElement("style");
      style.setAttribute("data-panel-embed", "1");
      style.textContent = "ha-card{box-shadow:none!important;border:0!important;background:transparent!important;padding:4px 6px!important;}";
      card.shadowRoot.appendChild(style);
    }
    _mountHost(selector, tag, current, config) {
      const host = this._rootEl.querySelector(selector);
      if (!host || !this._hass || !customElements.get(tag)) return current;
      let card = current;
      if (!card) {
        card = document.createElement(tag);
        card.setConfig(config);
      }
      host.textContent = "";
      host.appendChild(card);
      this._flattenEmbed(card);
      card.hass = this._hass;
      return card;
    }
    _runConfirm() {
      const kind = this._confirm; const entityId = this._confirmEntity;
      this._confirm = ""; this._confirmEntity = ""; this._render();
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
        this._historyKey = historyKey; this._loading = true; this._render();
        this._historyDown = await loadHistory(this._hass, data.rateDown);
        this._historyUp = await loadHistory(this._hass, data.rateUp);
        this._loading = false; this._render();
      }
      const callState = stateOf(this._hass, data.calls);
      const callsKey = `${data.calls}|${callState ? callState.last_updated : ""}`;
      if (data.calls && callsKey !== this._callsKey) {
        this._callsKey = callsKey;
        const result = await loadCalls(this._hass, data.calls);
        this._calls = result.calls; this._callsError = result.error; this._render();
      }
      const tempKey = `${this._page}|${data.temperatures.join(",")}`;
      if (this._page === "box" && tempKey !== this._tempKey) {
        this._tempKey = tempKey;
        const next = {};
        for (const id of data.temperatures) next[id] = await loadHistory(this._hass, id, 24);
        this._tempHistory = next;
        this._render();
      }
    }
    _scrollRoots() {
      const roots = [];
      const add = (node) => { if (node && !roots.includes(node)) roots.push(node); };
      add(typeof window !== "undefined" ? window : null);
      if (typeof document !== "undefined") {
        add(document.scrollingElement);
        add(document.documentElement);
        add(document.body);
      }
      let node = this.parentElement;
      while (node) {
        add(node);
        node = node.parentElement;
      }
      return roots;
    }
    _capturePageScroll() {
      return this._scrollRoots().map((node) => ({
        node,
        top: node === window ? window.scrollY : (node.scrollTop || 0),
        left: node === window ? window.scrollX : (node.scrollLeft || 0),
      }));
    }
    _restorePageScroll(saved) {
      (saved || []).forEach((item) => {
        if (!item || !item.node) return;
        if (item.node === window) window.scrollTo(item.left || 0, item.top || 0);
        else {
          item.node.scrollTop = item.top || 0;
          item.node.scrollLeft = item.left || 0;
        }
      });
    }
    _render() {
      if (!this._hass) return;
      const data = discoverPanelData(this._hass, this._entryId);
      if (!this._entryId && data.entries.length) this._entryId = data.entries[0];
      if (!this._playerId && data.players.length) this._playerId = data.players[0];
      const html = renderPanelHtml(this._hass, data, {
        narrow: this._narrow, title: this._title(), query: this._query, showOffline: this._showOffline,
        entryId: this._entryId, page: this._page, historyDown: this._historyDown, historyUp: this._historyUp,
        calls: this._calls, callsError: this._callsError, confirm: this._confirm, loading: this._loading,
        audioId: this._audioId, audioUrl: this._audioUrl,
        playerId: this._playerId, sortKey: this._sortKey, linkFilter: this._linkFilter, sheetId: this._sheetId,
        tempHistory: this._tempHistory, heroView: this._heroView,
      });
      const tntHost = this._rootEl.querySelector("[data-tnt-host]");
      const playerOverlay = this._tntCard && this._tntCard._els && this._tntCard._els.playerOverlay;
      const tvPlayerOpen = this._page === "tv" && playerOverlay && playerOverlay.hidden === false;
      if ((html === this._lastPanelHtml || tvPlayerOpen) && tntHost && this._tntCard && tntHost.contains(this._tntCard)) {
        this._tntCard.hass = this._hass;
        if (this._serverCard) this._serverCard.hass = this._hass;
        return;
      }
      const pageScroll = this._capturePageScroll();
      if (this._tntCard && typeof this._tntCard.captureViewState === "function") this._tntCard.captureViewState();
      [this._tntCard, this._serverCard].forEach((card) => { if (card && card.parentNode) card.parentNode.removeChild(card); });
      this._rootEl.innerHTML = html;
      this._lastPanelHtml = html;
      this._bindChart();
      this._bindArtwork();
      this._bindAppLogos();
      this._ensureCards();
      this._mountTnt();
      this._serverCard = this._mountHost("[data-server-host]", "freebox-server-card", this._serverCard, { entry_id: this._entryId });
      if (this._tntCard && typeof this._tntCard.restoreViewState === "function") this._tntCard.restoreViewState();
      this._restorePageScroll(pageScroll);
      if (typeof requestAnimationFrame === "function") {
        requestAnimationFrame(() => {
          if (this._tntCard && typeof this._tntCard.restoreViewState === "function") this._tntCard.restoreViewState();
          this._restorePageScroll(pageScroll);
        });
      }
    }
    _bindChart() {
      const wrap = this._rootEl.querySelector("[data-chart]");
      if (!wrap) return;
      const svg = wrap.querySelector("svg");
      const tip = wrap.querySelector(".chart-tip");
      const line = wrap.querySelector(".hover-line");
      if (!svg || !tip || !line) return;
      let payload = { down: [], up: [] };
      try { payload = JSON.parse(wrap.getAttribute("data-chart") || "{}"); } catch (err) { return; }
      svg.addEventListener("pointermove", (ev) => {
        const rect = svg.getBoundingClientRect();
        const ratio = Math.min(1, Math.max(0, (ev.clientX - rect.left) / rect.width));
        const count = Math.max((payload.down || []).length, (payload.up || []).length, 1);
        const index = Math.round(ratio * (count - 1));
        const x = 46 + ratio * (640 - 58);
        line.removeAttribute("hidden");
        line.setAttribute("x1", String(x));
        line.setAttribute("x2", String(x));
        const down = (payload.down || [])[index];
        const up = (payload.up || [])[index];
        tip.hidden = false;
        tip.style.left = `${Math.min(rect.width - 120, Math.max(8, ev.clientX - rect.left + 8))}px`;
        tip.style.top = "28px";
        const show = (value) => value == null ? "—" : Number(value).toLocaleString(localeOf(this._hass), { maximumFractionDigits: 1 });
        tip.textContent = `${t(this._hass, "legendDown")} ${show(down)} · ${t(this._hass, "legendUp")} ${show(up)}`;
      });
      svg.addEventListener("pointerleave", () => { tip.hidden = true; line.setAttribute("hidden", ""); });
    }
    _bindArtwork() {
      this._rootEl.querySelectorAll(".player-artwork").forEach((img) => {
        const fail = () => {
          img.hidden = true;
          const ph = img.parentNode && img.parentNode.querySelector(".player-art-ph");
          if (ph) ph.hidden = false;
        };
        img.addEventListener("error", fail);
        if (img.complete && !img.naturalWidth) fail();
      });
    }
    _bindAppLogos() {
      this._rootEl.querySelectorAll(".app-logo-img").forEach((img) => {
        const fail = () => {
          img.hidden = true;
          const fallback = img.parentNode && img.parentNode.querySelector(".app-fallback");
          if (fallback) fallback.hidden = false;
        };
        img.addEventListener("error", fail);
        if (img.complete && !img.naturalWidth) fail();
      });
    }
  }

  FreeboxHomexaPanel.discoverPanelData = discoverPanelData;
  FreeboxHomexaPanel.renderPanelHtml = renderPanelHtml;
  FreeboxHomexaPanel.t = t;
  FreeboxHomexaPanel.langOf = langOf;
  FreeboxHomexaPanel.formatPhone = formatPhone;
  FreeboxHomexaPanel.fmtRate = fmtRate;
  FreeboxHomexaPanel.I18N = I18N;
  FreeboxHomexaPanel.detectBoxFamily = detectBoxFamily;
  FreeboxHomexaPanel.boxIdentity = boxIdentity;
  if (!customElements.get("freebox-homexa-panel")) customElements.define("freebox-homexa-panel", FreeboxHomexaPanel);
})();

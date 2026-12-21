# Freebox Homexa — English Overview

**Freebox Homexa** is an independent, community-maintained Home Assistant integration (available in **HACS Default**) for the French **Freebox** ecosystem: Freebox Server, Freebox Player, Freebox Home (alarm, covers, sensors, cameras), Wi-Fi repeaters, telephony (FXS/DECT/voicemail), French/Belgian TNT TV guide, and TV recordings (PVR).

## Requirements
- **Home Assistant:** 2026.8.0 or newer
- **IoT class:** Local polling (`freebox-api>=1.3.1`)
- **Discovery:** Zeroconf (`_fbx-api._tcp.local.`)

## Quick installation
1. Open **HACS** in Home Assistant, search for **Freebox Homexa**, and download it.
2. Restart Home Assistant.
3. Go to **Settings → Devices & services → Add integration → Freebox Homexa**, enter your host (e.g. `mafreebox.freebox.fr`, port `443`), and confirm pairing on the Freebox screen.
4. Grant the needed permissions in **Freebox OS → Settings → Access management → Applications → Home Assistant**.

## Full documentation (French)
- [Installation](Installation.md) · [Configuration](Configuration.md) · [Entities & actions](Entites.md) · [Lovelace cards](Cartes-Lovelace.md) · [Automations](Automatisations.md) · [Compatibility](Compatibilite.md) · [FAQ](FAQ.md) · [Troubleshooting](Depannage.md)
- Community showcase guide: [Forum Domotique](https://xav59213.github.io/forumdomotique/sujets/4008-guide-utilisateur-freebox-homexa-de-linstallation-a-lutilisation-v28824/messages.html)

*Independent project, not affiliated with or supported by Free.*

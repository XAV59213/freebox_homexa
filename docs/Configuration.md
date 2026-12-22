# Configuration et options

Toutes les options ci-dessous proviennent directement du flux de configuration (`config_flow.py`) et des traductions françaises de l’intégration (`translations/fr.json`). Elles sont accessibles après l’installation via **Paramètres → Appareils et services → Freebox Homexa → Configurer**.

## 1. Connexion et reconfiguration

| Champ | Description | Valeur typique |
|---|---|---|
| **Nom d’hôte ou adresse IP** (`host`) | Hôte ou IP de la Freebox | `mafreebox.freebox.fr` ou `192.168.x.x` |
| **Port** (`port`) | Port HTTPS. `443` en local ; pour un domaine distant, le `https_port` publié par `/api_version` | `443` |

Une entrée peut être modifiée sans tout supprimer via **Reconfigurer** (même écran hôte/port) ou réautorisée via **Réautoriser** en cas de jeton révoqué. Plusieurs Freebox peuvent être ajoutées séparément.

## 2. Options générales (`general`)

| Option | Clé | Comportement |
|---|---|---|
| **Suivre les clients LAN (device trackers)** | `track_lan_clients` | Crée des `device_tracker` pour les téléphones, PC et objets vus par la Freebox. Désactivez si la présence est déjà gérée par une autre intégration. |
| **Créer les capteurs RSSI Wi-Fi** | `create_wifi_sensors` | Ajoute un capteur de force du signal (en dBm) dès qu’un client est vu en Wi-Fi, y compris après la configuration initiale. |
| **Créer des appareils pour les clients réseau** | `create_lan_devices` | **Décoché par défaut** : tracker et RSSI restent des entités seules (reliées à l’appareil d’une autre intégration s’il existe). **Coché** : un appareil par client, rangé par groupe (Amazon, Téléphones, Ordinateurs, TV & multimédia, Objets connectés, Consoles, Imprimantes, Autres). Décocher retire les appareils clients au rechargement. |
| **Intervalle Home (secondes)** | `home_poll_interval` | Fréquence de relevé pour PIR, contacts, alarme et volets. Désactivez l’intégration officielle Freebox avant de descendre à `5 s`. Par défaut : **15 s** (valeurs proposées : `5`, `10`, `15`, `20`, `25` ou `30` s). |
| **Code télécommande Player** | `remote_code` | Code à 8 chiffres affiché sur le Player (**Réglages → Système → Informations**). Utile pour alimentation, TV et chiffres. Laisser vide sans Player, ou sur Mini 4K / Pop (souvent pilotés via Android TV Remote). S’il y a plusieurs Players, des champs dédiés `remote_code_<ID>` sont proposés. |
| **Adresse du Player** | `player_host` | IP locale (ex. `192.168.x.x`) ou nom d’hôte (ex. `Freebox-Player.home`), sans `http://` ni chemin. Vide = `Freebox-Player.local`. S’il y a plusieurs Players, des champs `player_host_<ID>` sont prioritaires. |
| **Inclure le numéro dans les événements** | `event_include_number` | **Décoché par défaut.** Sans contact associé, les événements d’appel manqué et de nouveau message vocal indiquent « Inconnu » et n’emportent pas le numéro. |
| **Lecture de la messagerie sur un lecteur** | `voicemail_player_enabled` | **Activé par défaut.** Décochez pour masquer le bouton de lecture sur la carte Téléphone et refuser l’action `play_voicemail`. |
| **Afficher le panneau latéral** | `panel_enabled` | **Désactivé par défaut.** Ajoute une entrée dans la barre latérale de Home Assistant (incluant l’onglet « Ma box »). |
| **Titre du panneau latéral** | `panel_title` | Nom affiché dans la barre latérale (vide = `Freebox Homexa`). |
| **Administrateurs uniquement** | `panel_admin_only` | **Désactivé par défaut.** Activé : seuls les administrateurs voient le panneau latéral. |

## 3. Guide TNT (`tnt`)

| Option | Clé | Description |
|---|---|---|
| **Chaînes françaises (TNT + supplémentaires)** | `tnt_channels_france` | Sélection des chaînes françaises suivies. Les capteurs des chaînes décochées sont supprimés. |
| **Chaînes belges (RTBF)** | `tnt_channels_belgique` | Sélection des chaînes belges suivies. |
| **Clé API TMDB personnelle (facultatif)** | `tnt_tmdb_api_key` | Permet de récupérer les affiches de programmes. Sans clé personnelle, aucune affiche n’est téléchargée (aucune clé partagée n’est fournie). |
| **Lire la TV dans Home Assistant** | `tv_ha_playback` | **Désactivé par défaut.** Ajoute sur le carrousel TV le choix de lire la chaîne dans Home Assistant. Avec go2rtc, la lecture passe en WebRTC, la vidéo H.264 est copiée et l'audio est transcodé en Opus. Sans go2rtc, Home Assistant convertit le flux en HLS. Si la lecture dans le panneau échoue, « Ouvrir dans VLC » propose le flux IPTV, uniquement sur le réseau local de la Freebox. « Ouvrir Free TV » ouvre le site officiel https://tv.free.fr. Home Assistant doit être sur le réseau local de la Freebox. |

## 4. Profils de rappel TV (`profiles` / `add_profile`)

Permet de créer des profils nommés (par exemple un prénom ou une pièce) pour les rappels de programmes TNT, chacun regroupant :
- **Nom du profil** (`name`)
- **Appareil à notifier** (`notify_target`, facultatif)
- **Enceintes / TV pour l’annonce vocale** (`media_player_targets`, facultatif)
- **Moteur de synthèse vocale** (`tts_engine`, facultatif)
- **Volume de l’annonce** (`announce_volume`, facultatif)

## 5. Classement des appareils et répéteurs

- **Groupes des appareils** (`groups`) : conserve « Automatique » par défaut, ou permet de forcer le groupe d’un appareil Homexa (appliqué au rechargement).
- **Types des clients réseau** (`types`) : affine le sous-groupe des clients filaires et Wi-Fi (Serveurs, VM et conteneurs, Équipements réseau, Ordinateurs, etc.).
- **Fusionner un répéteur en double** (`repeaters`) : si un même répéteur Wi-Fi apparaît deux fois, permet de fusionner le doublon (`duplicate`) dans le répéteur principal (`target`), ou d’annuler toutes les fusions manuelles (`clear`).

## 6. Enregistrements TV — PVR (`pvr`)

| Option | Clé | Description |
|---|---|---|
| **Enregistrements TV (PVR)** | `pvr_enabled` | **Désactivé par défaut.** Aucune entité PVR n’est créée tant que la case reste décochée. Nécessite le droit PVR dans Freebox OS. |
| **Marge avant (minutes)** | `pvr_margin_before` | Minutes ajoutées avant le début d’un programme (surchargeable par appel de service). |
| **Marge après (minutes)** | `pvr_margin_after` | Minutes ajoutées après la fin d’un programme (surchargeable par appel de service). |
| **Qualité** | `pvr_quality` | `auto`, `HD`, `SD` ou `LD` (surchargeable par appel de service). |
| **Ajuster les répétitions d’après le guide** | `pvr_adjust_repeats` | **Activé par défaut.** Le jour de la diffusion, un même titre met à jour l’horaire et le sous-titre ; un titre différent envoie une notification. |
| **Téléphones à prévenir si le programme change** | `pvr_notify` | Notifications mobiles facultatives avec actions *Annuler* et *Garder* (une notification persistante est toujours créée). |
| **Correspondances manuelles de chaînes** | `pvr_channel_aliases` | Une correspondance par ligne au format `Nom du guide = Nom Freebox`. Les accents, le signe `+` et le suffixe `HD` sont déjà ignorés automatiquement. |

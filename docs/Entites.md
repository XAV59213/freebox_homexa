# Entités, actions et événements

Freebox Homexa charge **11 plateformes Home Assistant** : `alarm_control_panel`, `binary_sensor`, `button`, `calendar`, `camera`, `cover`, `device_tracker`, `media_player`, `remote`, `sensor` et `switch`.

Les entités créées dépendent de votre modèle de Freebox, des équipements détectés (Freebox Home, Player, répéteurs, disques, combinés DECT) et des options activées.

## 1. Freebox Server (système, réseau, stockage, ports LAN)

- **Capteurs (`sensor`)** :
  - `rate_down` (*Vitesse de téléchargement*), `rate_up` (*Vitesse de téléversement*)
  - `ipv4` (*IP Externe*), `uptime` (*Temps de fonctionnement*)
  - Températures système et `fan_rpm` (*Ventilateur {id}*)
  - `partition_free_space` (*{partition} espace libre*)
  - **Par port LAN du switch** (si le modèle expose l’API switch) : `port_link_speed` (*Vitesse du lien* en Mbit/s, activé par défaut), `port_rx_rate` et `port_tx_rate` (*Débit reçu / émis* en kB/s, **désactivés par défaut** — les activer déclenche la lecture des statistiques du port)
- **Capteurs binaires (`binary_sensor`)** :
  - `wifi_box` (*Wi-Fi Freebox*)
  - `raid_degraded` (*Array RAID {id} dégradé*)
  - `port_link` (*Lien {port}*, diagnostic connectivité)
- **Interrupteur (`switch`)** : `wifi` (*Wi-Fi*)
- **Bouton (`button`)** : `reboot` (*Redémarrer Freebox*)

## 2. Wi-Fi, répéteurs et clients LAN

- **Répéteurs Wi-Fi Free (F-RP01A)** : un appareil par répéteur avec `binary_sensor` *En ligne* (`repeater_online`) et capteurs clients.
- **Capteurs Wi-Fi globaux (`sensor`)** : `wifi_repeaters` (*Répéteurs Wi-Fi*), `wifi_clients` (*Clients Wi-Fi*), `wifi_clients_box` (*Clients Wi-Fi box*), `wifi_clients_total` (*Clients Wi-Fi total*), `wifi_client_list` (*Appareils connectés*), `wifi_client_list_box` (*Appareils sur le Wi-Fi box*), `lan_group_clients` (*Clients connectés*).
- **Clients réseau** (selon options `track_lan_clients` / `create_wifi_sensors`) :
  - `device_tracker` par équipement suivi
  - `sensor` `wifi_signal` / `wifi_signal_named` (*Signal Wi-Fi* en dBm)

## 3. Téléphonie (appels, FXS, DECT, messagerie vocale)

- **Capteurs (`sensor`)** : `missed` (*Appels manqués*), `calls_log` (*Derniers appels*), `voicemail_unread` (*Messages vocaux non lus*)
- **Capteurs binaires DECT (`binary_sensor`)** : par combiné, `dect_ringing` (*Sonne*) et `dect_off_hook` (*Décroché*)
- **Boutons (`button`)** : `mark_calls_as_read` (*Marquer les appels comme lus*), `start_fxs_ring` / `stop_fxs_ring` (*Démarrer / Arrêter la sonnerie FXS*), `start_dect_ring` / `stop_dect_ring` (*Faire sonner / Arrêter la sonnerie DECT*, si au moins un combiné DECT est présent)

## 4. Freebox Home et alarme

Détection automatique des équipements Freebox Home :
- **Alarme (`alarm_control_panel`)** : 3 modes comme dans l’app Freebox — **Présent** (`armed_home`), **Absent** (`armed_away`), **Désarmé** (`disarmed`).
- **Capteurs binaires (`binary_sensor`)** : détecteurs de mouvement PIR, contacts d’ouverture porte/fenêtre (DWS), autoprotection (`tamper`), capteurs d’état de volets.
- **Capteurs (`sensor`)** : batterie des équipements Home (`FreeboxBatterySensor`).
- **Volets roulants (`cover`)** : volets standards et volets RTS (sans retour d’état), accompagnés d’un `switch` local `invert_switch` (*Inversion Positionnement*).
- **Caméras (`camera`)** : caméras Freebox Home (`FreeboxCamera`).

## 5. Freebox Player et télécommande

- **Lecteur multimédia (`media_player`)** : marche/arrêt, volume, muet, lecture/pause, source (`TV`, `HDMI (CEC)`, applications) et lecture audio AirMedia (`media_player.play_media`).
- **Télécommande (`remote`)** : envoi de touches vers le Player.
- **Boutons (`button`)** :
  - Touches de navigation et contrôle : Accueil, Retour, OK, Haut, Bas, Gauche, Droite, TV, Muet, Volume +/-, Programme +/-, Lecture, Info, Guide TV, Liste, Rouge, Vert, Jaune, Bleu, chiffres `0` à `9`.
  - Raccourcis d’applications : YouTube, Netflix, Disney+, Prime Video, Navigateur, Canal+, Max, Apple TV.

## 6. Guide TV / TNT et Enregistrements TV (PVR)

- **Calendrier (`calendar`)** : `tv_guide` (*Guide TV*).
- **Capteurs TNT (`sensor`)** : un capteur `tnt_channel` par chaîne sélectionnée dans les options Guide TNT.
- **Enregistrements TV — PVR** (uniquement si `pvr_enabled` est coché) :
  - `binary_sensor` `pvr_recording` (*Enregistrement en cours*)
  - `sensor` `pvr_scheduled` (*Enregistrements programmés*) et `pvr_next` (*Prochain enregistrement*)

## 7. Actions (services) exposées

Toutes les actions sont dans le domaine `freebox_homexa` (`services.yaml`) :

- **Système & Player :** `reboot`, `reload`, `remote`
- **Téléphonie & messagerie :** `start_fxs_ring`, `stop_fxs_ring`, `start_dect_ring`, `stop_dect_ring`, `mark_voicemail_read`, `delete_voicemail`, `play_voicemail`
- **Rappels TNT :** `schedule_reminder`, `cancel_reminder`, `get_reminder_status`
- **Enregistrements TV (PVR) :** `record`, `cancel`, `pause_record`, `resume_record`, `stop_record`, `delete_finished`, `pause_repeat`, `resume_repeat`, `stop_repeat`

## 8. Événements Home Assistant

- `freebox_homexa_missed_call` : émis lors d’un appel manqué.
- `freebox_homexa_new_voicemail` : émis lors d’un nouveau message vocal.

*Confidentialité :* par défaut (`event_include_number` décoché), le numéro n’est pas inclus dans ces événements.

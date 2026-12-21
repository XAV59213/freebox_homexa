# Exemples d’automatisations

Tous les exemples ci-dessous utilisent les actions, événements et noms d’entités réels de Freebox Homexa. Adaptez les `entity_id` et services `notify.*` à votre installation.

> **Bonne pratique disponibilité :** si la Freebox est brièvement injoignable, les entités passent à `unavailable` puis reviennent à leur état normal. Ajoutez `not_from: [unavailable, unknown]` sur vos déclencheurs `state` pour éviter un faux déclenchement au retour de la box.

## 1. Sirène sur le Freebox Player quand l’alarme se déclenche

Utilise le son d’alarme intégré (`freebox_homexa://sound/alarme_sirene` ; `freebox_homexa://sound/alarme_bip` est aussi inclus).

```yaml
alias: Freebox — Sirène du Player si l'alarme se déclenche
triggers:
  - trigger: state
    entity_id: alarm_control_panel.systeme_d_alarme
    to: triggered
    not_from:
      - unavailable
      - unknown
actions:
  - action: media_player.play_media
    target:
      entity_id: media_player.freebox_player
    data:
      media_content_id: freebox_homexa://sound/alarme_sirene
      media_content_type: audio/mpeg
```

## 2. Faire sonner le téléphone fixe (port FXS) pendant 5 secondes

Utile comme alerte sonore (sonnette, fuite d’eau, portail ouvert). Nécessite le droit **Téléphonie** dans Freebox OS.

```yaml
alias: Freebox — Sonnerie FXS courte sur alerte
triggers:
  - trigger: state
    entity_id: binary_sensor.sonnette_entree
    to: "on"
actions:
  - action: freebox_homexa.start_fxs_ring
    data:
      duration: 5
```

*(Pour des combinés DECT, utilisez `freebox_homexa.start_dect_ring` avec `duration` entre 1 et 300 s, 30 s par défaut.)*

## 3. Notification sur appel manqué

Déclenchée par l’événement natif `freebox_homexa_missed_call`.

```yaml
alias: Freebox — Notification d'appel manqué
triggers:
  - trigger: event
    event_type: freebox_homexa_missed_call
actions:
  - action: notify.mobile_app_mon_telephone
    data:
      title: Appel manqué sur la Freebox
      message: "Appel manqué reçu (consultez la carte Homexa Appels)."
```

*(Même principe avec `freebox_homexa_new_voicemail` pour un nouveau message vocal.)*

## 4. Couper le Wi-Fi de la Freebox la nuit

```yaml
alias: Freebox — Couper le Wi-Fi la nuit
triggers:
  - trigger: time
    at: "00:30:00"
actions:
  - action: switch.turn_off
    target:
      entity_id: switch.<nom_de_votre_freebox>_wi_fi
```

*L’`entity_id` dépend du nom de votre appareil Freebox Server dans Home Assistant (par exemple `switch.freebox_delta_wi_fi` ou `switch.freebox_server_wi_fi`).*

## 5. Programmer un enregistrement TV (PVR)

Nécessite l’option **Enregistrements TV (PVR)** activée et le droit PVR accordé dans Freebox OS.

```yaml
alias: Freebox — Enregistrer le programme de première partie de soirée
actions:
  - action: freebox_homexa.record
    data:
      entity_id: sensor.<votre_chaine_tnt>
      slot: prime_time
      quality: hd
```

*En mode Guide TNT, indiquez `entity_id` (un capteur de chaîne TNT Homexa) et `slot` (`now`, `next`, `prime_time` ou `second_part`). En mode manuel, utilisez `channel_name` (ou `channel_uuid`), `title`, `start` et `end` (ou `end_time`). Options facultatives : `subtitle`, `repeat_weekly`, `margin_before`, `margin_after`, `quality` (`auto`, `hd`, `sd`, `ld`), `config_entry_id` et `device_id`.*

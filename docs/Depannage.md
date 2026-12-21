# Dépannage

| Erreur / symptôme | Cause probable | Correctif |
|---|---|---|
| `via_device` deprecated | Home Assistant 2026+ | Utiliser la version **28.8.x** (`via_device_id`) |
| `bad_json` sur une commande Home | Payload API incomplet | Mettre à jour en **28.8+** (envoie `{"value": ...}`) |
| Alarme : 2 boutons seulement | Slot *Présent* non exposé | Mettre à jour en **28.8+** |
| Répéteur Wi-Fi absent ou en double | Hôte LAN pas encore vu, ou deux entrées détectées | Redémarrer HA, vérifier que le F-RP01A est allumé ; en cas de doublon, utiliser **Configurer → Fusionner un répéteur en double** |
| Player introuvable ou touches inactives | Droit API Player manquant, code télécommande ou hôte incorrect | Vérifier le droit Player dans Freebox OS, le code à 8 chiffres (**Réglages → Système → Informations**) et l’adresse IP/hôte du Player |
| HDMI ne change pas l’entrée TV | Limite CEC | Comportement attendu : réveil TV (*One Touch Play*) uniquement |
| Setup entry échoue au chargement d’une plateforme | Fichier plateforme manquant ou mise à jour incomplète | Mettre à jour l’intégration via HACS puis redémarrer Home Assistant |
| Sonnerie FXS ou DECT refusée | Droit *Téléphonie* absent, pas de port FXS ou DECT coupé | Autoriser **Téléphonie** dans Freebox OS puis recharger l’intégration |
| Appairage : `SSL WRONG_VERSION_NUMBER` | HTTPS tenté sur un port non TLS (souvent l’ancien port 80) | Utiliser le port **443** en local, ou le `https_port` de `/api_version` en distant (une entrée en port 80 est corrigée automatiquement) |
| Ports LAN absents | Modèle sans API switch, droit refusé ou liste vide | Aucune entité n’est créée ; un refus explicite ouvre une réparation « switch » dans Home Assistant |
| Enregistrements TV (PVR) refusés | Droit PVR non coché dans Freebox OS | Ouvrir Freebox OS → Paramètres → Gestion des accès → Applications → cocher **Enregistrements TV (PVR)** puis recharger |
| Affiches absentes sur le Guide TNT | Aucune clé API TMDB personnelle renseignée | Renseigner votre propre clé dans **Configurer → Guide TNT** (aucune clé partagée n’est fournie) |

## Activer les journaux de débogage

Filtre de logs : `custom_components.freebox_homexa`.

```yaml
logger:
  default: info
  logs:
    custom_components.freebox_homexa: debug
```

En cas de perte de connexion avec la Freebox, le journal n’affiche qu’une seule entrée « Freebox injoignable » (niveau info) puis « Freebox de nouveau joignable » au retour.

*Avant de partager un journal ou une capture sur GitHub ou le forum, masquez toujours vos adresses IP, adresses MAC, numéros de téléphone, jetons et noms personnels.*

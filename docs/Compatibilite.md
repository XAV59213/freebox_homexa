# Compatibilité et prérequis

## Prérequis techniques

- **Home Assistant :** version **2026.8.0** ou plus récente (`hacs.json`).
- **Bibliothèque Python :** `freebox-api>=1.3.1` (installée automatiquement par Home Assistant).
- **Classe IoT :** `local_polling` (communication locale avec la Freebox).
- **Découverte :** Zeroconf (`_fbx-api._tcp.local.`).
- **Dépendances Home Assistant :** `ffmpeg`, `http`, `media_source`, `frontend`, `panel_custom`, `websocket_api`.

## Modèles de Freebox

- **Freebox Server :** Delta, Pop, Ultra et Révolution (ainsi qu’un rendu dédié dans l’onglet « Ma box » pour **Delta Server**, **Player Devialet** et **Pop S**, les autres modèles affichant une illustration simplifiée).
  - Les **ports LAN du switch** ne sont exposés que sur les modèles dont l’API Freebox OS fournit le module switch.
  - Les fonctions **Freebox Home** (alarme, volets, détecteurs, caméras) concernent les Freebox équipées du pack/module Home (notamment Delta).
  - La sonnerie **FXS** nécessite un port téléphonique FXS actif ; le **DECT** nécessite au moins un combiné associé.
- **Répéteurs Wi-Fi Free :** F-RP01A.
- **Freebox Player :** testés sur **Freebox Player Devialet**, **Mini 4K** et **Pop** (bascule automatique d’API v6 / v8 ; pour Mini 4K / Pop, Android TV Remote reste souvent complémentaire).

## Limites connues

- **HDMI (CEC) sur le Player :** réveille le téléviseur (*One Touch Play*) puis lance la TV ; ce n’est pas un sélecteur d’entrée HDMI 1/2/3 du téléviseur.
- **Volets RTS :** sans retour d’état, ils ne passent jamais `unavailable` pour cause de nœud injoignable.
- **API PVR :** signalée instable par Free ; une erreur PVR est isolée et ne bloque pas le reste de Homexa.
- **Lecture vocale sur Alexa / Echo :** en mode « au mieux », nécessite une URL HTTPS publique (Nabu Casa ou accès externe).
- **État DECT « Décroché » :** dépend du champ `on_hook` renvoyé par la box, qui peut manquer ou arriver avec retard.
- **Cohabitation avec l’intégration officielle Freebox :** il est recommandé de désactiver l’intégration officielle avant de baisser `home_poll_interval` à 5 s.

# Cartes Lovelace et panneau latéral

Freebox Homexa embarque **6 cartes Lovelace** et **1 panneau latéral**. Tout est enregistré automatiquement par l’intégration : vous n’avez aucune ressource JavaScript à déclarer manuellement.

## 1. Les 6 cartes Lovelace

### Carte « Freebox Server » (`custom:freebox-server-card`)
Affiche l’état de la connexion, la santé système (températures, ventilateurs), les débits réseau, les appels manqués et un accès rapide au redémarrage.

```yaml
type: custom:freebox-server-card
# title: Salon          # facultatif, sinon le nom du modèle
# entry_id: abc123def456  # facultatif ; utile s'il y a plusieurs Freebox
```

### Carte « Freebox Homexa » (`custom:freebox-homexa-card`)
Carte générale de pilotage et de vue d’ensemble Freebox Homexa (alarme, Player, éléments Freebox Home).

```yaml
type: custom:freebox-homexa-card
```

### Carte « Homexa Appels » (`custom:homexa-calls-card`)
Affiche l’historique des appels et les appels manqués.

```yaml
type: custom:homexa-calls-card
```

### Carte « Homexa Téléphone » (`custom:homexa-phone-card`)
Regroupe la sonnerie FXS/DECT, la messagerie vocale et la lecture sur un lecteur multimédia.

```yaml
type: custom:homexa-phone-card
title: Téléphone
media_players:
  - media_player.salon
  - media_player.cuisine
show_number: false
show_calls: false
```

### Carte « Homexa TNT » (`custom:homexa-tnt-card`)
Affiche le guide des programmes TNT configurés et permet de programmer des rappels (éditeur visuel intégré). Si l’option **Lire la TV dans Home Assistant** est activée, chaque tuile du carrousel propose **Lire sur le Freebox Player** ou **Lire dans Home Assistant**.

```yaml
type: custom:homexa-tnt-card
```

### Carte « Homexa PVR » (`custom:homexa-pvr-card`)
Permet de suivre, programmer, mettre en pause ou supprimer les enregistrements TV (nécessite l’option PVR activée ; éditeur visuel intégré).

```yaml
type: custom:homexa-pvr-card
```

## 2. Panneau latéral « Freebox Homexa » (`freebox-homexa-panel`)

Activez l’option **Afficher le panneau latéral** dans **Configurer → Options générales** (vous pouvez personnaliser son titre et le restreindre aux administrateurs).

Il ajoute une entrée dans la barre latérale de Home Assistant, incluant notamment l’onglet **« Ma box »** qui affiche un rendu adapté au modèle détecté (**Delta Server**, **Player Devialet**, **Pop S**, ou illustration simplifiée pour les autres modèles), avec légendes des composants et mini-graphique des températures sur 24 h.

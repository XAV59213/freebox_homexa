# Foire aux questions (FAQ)

### Faut-il ajouter un dépôt personnalisé dans HACS ?
Non. Freebox Homexa est désormais dans la **bibliothèque officielle de HACS**. Recherchez simplement « Freebox Homexa » dans HACS.

### Puis-je utiliser Freebox Homexa en même temps que l’intégration officielle Freebox ?
C’est techniquement possible, mais si vous réduisez l’intervalle Home à 5 secondes, il est recommandé de **désactiver l’intégration officielle** pour éviter de multiplier les requêtes vers la Freebox.

### Dois-je ajouter des ressources Lovelace manuellement ?
Non. Les 6 cartes Lovelace et le panneau latéral sont enregistrés automatiquement par l’intégration.

### Pourquoi je ne vois pas les entités d’enregistrements TV (PVR) ?
L’option **Enregistrements TV (PVR)** est **désactivée par défaut**. Activez-la dans **Configurer → Enregistrements TV (PVR)** et accordez le droit PVR dans Freebox OS.

### Pourquoi les débits reçu/émis des ports LAN sont-ils absents ?
Ils sont créés **désactivés par défaut** pour alléger le polling. Activez-les manuellement dans les entités du Freebox Server si vous souhaitez suivre le débit par port.

### Pourquoi les numéros de téléphone n’apparaissent-ils pas dans les événements ?
Par choix de confidentialité, l’option **Inclure le numéro dans les événements** est décochée par défaut. Sans contact connu, l’événement indique « Inconnu ».

### Comment éviter qu’une automatisation se déclenche quand la Freebox redémarre ?
Ajoutez `not_from: [unavailable, unknown]` à votre déclencheur `state`. Voir [Automatisations](Automatisations.md).

### Où obtenir de l’aide ou suivre les évolutions ?
- Guide et discussions en français : [Forum Domotique / Vitrine](https://xav59213.github.io/forumdomotique/sujets/4008-guide-utilisateur-freebox-homexa-de-linstallation-a-lutilisation-v28824/messages.html)
- Signalement de bugs : [Issues GitHub](https://github.com/XAV59213/freebox_homexa/issues)

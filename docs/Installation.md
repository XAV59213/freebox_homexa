# Installation de Freebox Homexa

## 1. Via HACS (recommandé)

Freebox Homexa est disponible dans la **bibliothèque officielle de HACS** :

1. Ouvrez **HACS** dans Home Assistant.
2. Recherchez **Freebox Homexa**.
3. Cliquez sur **Télécharger**.
4. **Redémarrez Home Assistant**.

### Dépôt personnalisé (secours)

Si l’intégration n’apparaît pas encore dans votre liste HACS :

1. HACS → menu **⋮** → **Dépôts personnalisés**.
2. URL : `https://github.com/XAV59213/freebox_homexa`
3. Catégorie : **Intégration**.
4. Téléchargez **Freebox Homexa** puis **redémarrez Home Assistant**.

## 2. Installation manuelle

1. Téléchargez l’archive `freebox_homexa.zip` depuis la [dernière release GitHub](https://github.com/XAV59213/freebox_homexa/releases/latest).
2. Copiez le dossier `custom_components/freebox_homexa` dans le répertoire `/config/custom_components/freebox_homexa` de votre Home Assistant.
3. **Redémarrez Home Assistant**.

## 3. Appairage avec la Freebox

1. Allez dans **Paramètres → Appareils et services → Ajouter une intégration → Freebox Homexa** (ou via le raccourci [My Home Assistant](https://my.home-assistant.io/redirect/config_flow_start/?domain=freebox_homexa)).
2. Renseignez l’hôte (par exemple `mafreebox.freebox.fr` ou votre nom de domaine distant `xxxxx.fbxos.fr`) et le port HTTPS (`443` en local ; pour un accès distant, le `https_port` indiqué par `/api_version`).
   - *Astuce :* la découverte automatique Zeroconf (`_fbx-api._tcp.local.`) peut proposer votre Freebox directement dans Home Assistant.
3. **Validez l’autorisation sur l’écran ou la façade de la Freebox** dans le délai imparti.
4. Choisissez vos premières options (suivi des clients LAN, intervalle Home, code télécommande Player, etc.).

## 4. Accorder les droits dans Freebox OS

Par défaut, la Freebox n’accorde que des droits minimaux à une nouvelle application. Pour activer toutes les fonctions souhaitées, ouvrez **Freebox OS → Paramètres de la Freebox → Gestion des accès → onglet Applications → Home Assistant** et cochez les permissions utiles :

- **Modification des réglages de la Freebox** (redémarrage, Wi-Fi, etc.)
- **Gestion de l’alarme et maison connectée** (Freebox Home : alarme, volets, détecteurs, caméras)
- **Accès au lecteur / Player** (pilotage du Freebox Player)
- **Accès au journal d’appels et à la téléphonie** (appels manqués, sonnerie FXS/DECT, messagerie vocale)
- **Enregistrements TV (PVR)** (uniquement si vous activez l’option PVR)

Après avoir modifié les droits dans Freebox OS, rechargez l’intégration dans Home Assistant (**Paramètres → Appareils et services → Freebox Homexa → ⋮ → Recharger**).

## 5. Mise à jour et suppression

- **Mise à jour :** via HACS (recommandé), puis redémarrage de Home Assistant.
- **Suppression :** retirez l’entrée dans **Paramètres → Appareils et services → Freebox Homexa**, puis désinstallez le dépôt dans HACS et redémarrez Home Assistant. Vous pouvez aussi révoquer l’application dans Freebox OS si vous ne l’utilisez plus.

*Note :* les 6 cartes Lovelace et le panneau latéral sont embarqués avec l’intégration ; aucun ajout manuel dans les ressources Lovelace n’est nécessaire.

# 🔫 Cartel 13 — Bot Discord RP Nova Life

Bot Discord complet pour le serveur du **Cartel 13** sur **Nova Life** (Steam).  
Gestion des tickets, hiérarchie, recrutement, activité, modération et commandes RP.

---

## 📦 Installation

### Prérequis
- **Python 3.10+** installé sur ta machine
- Un **bot Discord** créé sur le [Discord Developer Portal](https://discord.com/developers/applications)

### Étapes

**1. Télécharger et extraire le bot**
```
Extrais le dossier cartel13_bot où tu veux
```

**2. Installer les dépendances**
```bash
cd cartel13_bot
pip install -r requirements.txt
```

**3. Configurer le token**
```bash
# Renomme .env.example en .env
# Ouvre .env et remplace METS_TON_TOKEN_ICI par ton vrai token Discord
```

**4. Créer le bot sur Discord Developer Portal**
- Va sur https://discord.com/developers/applications
- Clique "New Application" → nomme-le "Cartel 13"
- Onglet "Bot" → clique "Reset Token" → copie le token dans ton `.env`
- Active ces **Privileged Intents** :
  - ✅ Server Members Intent
  - ✅ Message Content Intent
  - ✅ Presence Intent
- Onglet "OAuth2" → "URL Generator" → coche `bot` + `applications.commands`
- Permissions : `Administrator` (ou personnalise selon tes besoins)
- Copie le lien généré et invite le bot sur ton serveur

**5. Lancer le bot**
```bash
python bot.py
```

---

## ⚙️ Configuration initiale (dans Discord)

Une fois le bot lancé et présent sur ton serveur :

```
/config salon logs       #logs          → Salon où le bot loggue les actions
/config salon bienvenue  #bienvenue     → Salon d'accueil des nouveaux membres
/config salon tickets    #catégorie     → Catégorie Discord pour les tickets
/config salon candidatures #candidatures → Salon des votes de recrutement
/config salon archives   #archives      → Archivage des tickets fermés

/config role staff       @Staff         → Rôle(s) pouvant gérer les tickets
/config role officier    @Officier      → Rôle(s) pouvant voter les candidatures
/config role membre      @Recrue        → Rôle attribué automatiquement à l'acceptation
```

Ensuite, crée le panneau de tickets :
```
/ticket setup #salon-tickets
```

Vérifie l'état global de la config :
```
/status
```

---

## 🎫 Système de Tickets

| Commande | Description |
|----------|-------------|
| `/ticket setup #salon` | Crée le panneau de sélection des tickets |
| `/ticket close` | Ferme le ticket actuel (avec confirmation) |
| `/ticket add @membre` | Ajoute quelqu'un au ticket |
| `/ticket remove @membre` | Retire quelqu'un du ticket |
| `/ticket list` | Liste tous les tickets ouverts |
| `/ticket setdelay <heures>` | Délai d'auto-fermeture (défaut : 24h) |

**Auto-fermeture :**
- Après **12h d'inactivité** → le bot envoie un avertissement dans le ticket
- Après **24h d'inactivité** → fermeture automatique + transcript HTML archivé
- Les délais sont entièrement configurables

---

## 🎖️ Hiérarchie & Grades

| Commande | Description |
|----------|-------------|
| `/grade set @membre <grade>` | Attribue un grade (gère les rôles auto) |
| `/grade info [@membre]` | Fiche grade d'un membre |
| `/grade list` | Liste tous les membres par grade |
| `/grade promo @membre <grade>` | Annonce une promotion publiquement |
| `/membre <pseudo>` | Enregistre son pseudo in-game |

**Grades disponibles par défaut :**
Capo → Sous-Capo → Soldato → Associé → Recrue → Prospect

---

## 📋 Recrutement

| Commande | Description |
|----------|-------------|
| `/recrutement postuler` | Ouvre un formulaire de candidature (modal Discord) |

**Fonctionnement :**
1. Le candidat utilise `/recrutement postuler` → remplit le formulaire
2. La candidature apparaît dans le salon candidatures avec boutons ✅❌
3. Les officiers votent (nombre de votes configurables)
4. À l'acceptation : rôle Recrue attribué automatiquement + DM au candidat

---

## 📊 Activité

| Commande | Description |
|----------|-------------|
| `/activite check` | Liste les membres inactifs |
| `/activite voir [@membre]` | Voir la dernière activité d'un membre |
| `/activite config` | Configurer les seuils d'inactivité |
| `/activite noter @membre <note>` | Ajouter une note sur un membre |

**Automatismes :**
- Toute activité (message, vocal) met à jour la dernière activité
- Après **7 jours** sans activité → DM d'avertissement automatique
- Après **14 jours** sans activité → kick automatique avec DM
- Délais configurables avec `/activite config`

---

## 🛡️ Modération

| Commande | Description |
|----------|-------------|
| `/warn @membre <raison>` | Avertir un membre (DM envoyé) |
| `/mute @membre <minutes> <raison>` | Mettre en timeout |
| `/unmute @membre` | Retirer le timeout |
| `/kick @membre <raison>` | Expulser du serveur |
| `/ban @membre <raison>` | Bannir du serveur |
| `/unban <user_id>` | Débannir |
| `/clear <nombre>` | Supprimer N messages |
| `/logs [limite]` | Afficher les derniers logs de modération |

---

## 🎭 Commandes RP Nova Life

| Commande | Description |
|----------|-------------|
| `/rp annonce <titre> <contenu>` | Publier une annonce officielle |
| `/rp deal <partenaire> <desc> <valeur>` | Enregistrer un deal RP |
| `/rp alerte <type> <zone> <détails>` | Lancer une alerte (police, rival...) |
| `/rp fiche [@membre]` | Afficher la fiche RP complète |
| `/rp reuniondebriefing <titre> <résumé>` | Post de réunion |

---

## 💬 Messages personnalisables

Tous les messages automatiques du bot sont modifiables :

```
/msg edit bienvenue        Texte du message de bienvenue
/msg edit ticket_welcome   Accueil dans un nouveau ticket
/msg edit inactif_warn     Avertissement d'inactivité
/msg edit recrutement_accept  Message d'acceptation
/msg edit recrutement_refuse  Message de refus
```

**Variables disponibles :** `{user}` `{grade}` `{date}` `{ticket_id}` `{serveur}`

---

## 📁 Structure des fichiers

```
cartel13_bot/
├── bot.py              ← Point d'entrée, lancement du bot
├── .env                ← Token Discord (à créer depuis .env.example)
├── requirements.txt    ← Dépendances Python
├── data/               ← Créé automatiquement
│   ├── cartel13.db     ← Base de données SQLite
│   └── bot.log         ← Logs du bot
├── utils/
│   ├── database.py     ← Gestion base de données
│   ├── config_manager.py ← Gestionnaire de configuration
│   └── helpers.py      ← Fonctions utilitaires (embeds, etc.)
└── cogs/
    ├── tickets.py      ← Système de tickets
    ├── hierarchy.py    ← Grades et recrutement
    ├── activity.py     ← Suivi d'activité
    ├── moderation.py   ← Modération
    ├── config.py       ← Configuration
    ├── welcome.py      ← Bienvenue
    └── rp.py           ← Commandes RP Nova Life
```

---

## ❓ Problèmes courants

**Le bot ne répond pas aux commandes slash**
→ Attendre quelques minutes après le démarrage (sync Discord peut prendre du temps)
→ Vérifier que le bot a la permission "applications.commands"

**Erreur "Missing Permissions"**
→ Le bot a besoin des permissions : Manage Channels, Manage Roles, Kick Members, Ban Members, Moderate Members, Send Messages, Read Message History

**Les tickets ne se créent pas**
→ Vérifier que `/config salon tickets` est bien configuré avec une **Catégorie** (pas un salon)

---

*Bot développé pour le Cartel 13 — Nova Life RP 🔫*

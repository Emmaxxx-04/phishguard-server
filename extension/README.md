# Extension FishGuard (Chrome, Manifest V3)

<<<<<<< HEAD
Version 1.4.0.
=======
Version 1.3.0.
>>>>>>> 1fb514dd70f6e0c1c6faec2785abe25db60a6600

## Ce qu'elle protège

| Où | Comment | Ce qui est envoyé au serveur |
|---|---|---|
| Tous les sites | Vérifie chaque lien externe au clic, bloque si dangereux | L'adresse du lien, sans `?paramètres` ni `#ancre` |
| Tous les sites | Repère localement les pages de phishing (champ mot de passe/OTP/carte, demande de code PIN, urgence...) | Rien pour une page ordinaire. Pour une page à risque : son adresse sans paramètres et des codes de signaux, jamais son texte |
| WhatsApp Web, Telegram Web, Messenger | Analyse chaque message **sur l'appareil**, pastille « FishGuard : SUSPECT/PHISHING », liens protégés | Rien pour les messages. L'adresse des liens d'un message suspect uniquement |
<<<<<<< HEAD
| Gmail, Outlook Web | Analyse complète de l'email ouvert (règles + liens + modèle ML), fine barre « Prudence » ou « Dangereux » (détail sous « Pourquoi ? »), pastille verte si rien à signaler | Sujet et corps de l'email ouvert, et pour Gmail le verdict d'authentification de l'expéditeur (DMARC réussi ou non, domaine vérifié) lu sur l'appareil dans « Afficher l'original » ; jamais le message brut |
=======
| Gmail, Outlook Web | Analyse complète de l'email ouvert (règles + liens + modèle ML), fine barre « Prudence » ou « Dangereux » (détail sous « Pourquoi ? »), pastille verte si rien à signaler | Sujet et corps de l'email ouvert |
>>>>>>> 1fb514dd70f6e0c1c6faec2785abe25db60a6600

Au-delà de 85 % de risque, l'onglet est fermé, remplacé par une page d'avertissement, et les cookies du site sont effacés.

## Installer en mode développeur

1. `chrome://extensions` → activer le **mode développeur**
2. **Charger l'extension non empaquetée** → choisir ce dossier `extension/`
3. La page de réglages s'ouvre : cliquer **Récupérer ma clé automatiquement** (être connecté sur fishguard.me)

Le serveur crée alors une clé dédiée à ce navigateur (visible et révocable dans Réglages > Connexions) et ne la renvoie qu'une seule fois : il n'en garde que l'empreinte. Une reconnexion remplace et révoque l'ancienne clé de ce navigateur.

Sans clé API, l'extension ne contacte pas le serveur : seule l'analyse locale des messageries fonctionne.

## Architecture

- `background.js` : seul point de contact avec le serveur (clé API, délai max 4 s, cache des verdicts, état par site, notifications, blocage)
- `lib/rules.js` : moteur de signaux local (aucun réseau)
- `lib/ui.js` : bandeaux et avertissements (texte inséré via `textContent`, jamais `innerHTML`)
- `lib/gmail-auth.js` : lit dans « Afficher l'original » le verdict DMARC posé par Gmail (`Authentication-Results: mx.google.com`), pour ne pas confondre une vraie alerte de banque avec une usurpation
- `global-guard.js`, `page-monitor.js`, `content.js` (Gmail), `messaging.js` (WhatsApp, Telegram, Messenger, Outlook)
- `popup.html` : état de la protection, site actuel, pause

Les sélecteurs des messageries sont regroupés en tête de `messaging.js`, car ces sites changent régulièrement leur code.

## Tests

```bash
node --test extension-tests/rules.test.js          # moteur local
npm i --no-save playwright && npx playwright install chromium
node extension-tests/e2e.js                        # bout en bout dans Chromium
```

# PhishGuard

**Détection automatique de phishing — email, SMS & liens web, avec une spécialisation Mobile Money pour le Togo.**

PhishGuard analyse automatiquement les messages et liens reçus par un utilisateur — sans qu'il ait besoin de vérifier quoi que ce soit manuellement — pour détecter les tentatives de phishing (arnaques Mobile Money, faux colis, fausses offres d'emploi, fraude professionnelle, usurpation de grandes marques...).

🔗 **Démo en ligne :** [manuxx4.pythonanywhere.com](https://manuxx4.pythonanywhere.com)

Projet réalisé dans le cadre de la compétition **JPOPE 2026** (iP Net Institute of Technology, Lomé, Togo) — sélectionné au premier tour.

---

## Sommaire

- [Fonctionnalités](#fonctionnalités)
- [Architecture](#architecture)
- [Stack technique](#stack-technique)
- [Installation locale](#installation-locale)
- [Configuration](#configuration)
- [Structure du projet](#structure-du-projet)
- [API](#api)
- [Espace Entreprise](#espace-entreprise)
- [Clients (extension, mobile, Outlook)](#clients)
- [Tests](#tests)
- [Feuille de route](#feuille-de-route)

---

## Fonctionnalités

- **Analyse automatique en temps réel** — email (IMAP), SMS (app mobile), liens web (extension navigateur), pas un outil qu'on interroge manuellement
- **Moteur hybride explicable** — règles heuristiques + forensic de domaine (typosquatting, punycode, domaines à l'aspect généré aléatoirement) + machine learning (TF-IDF + Régression Logistique), avec justification systématique de chaque alerte
- **Détection de campagnes coordonnées** — corrèle plusieurs signalements pour identifier une attaque coordonnée plutôt qu'un message isolé, avec un seuil de confirmation à sources distinctes
- **Enrichissement optionnel** via VirusTotal (réputation ~70 antivirus) et URLScan.io (capture d'écran en direct), jamais dans le flux critique
- **Boucle d'amélioration continue** — correction manuelle des alertes, alimentant un futur ré-entraînement du modèle
- **Vérifier un message** (`/check-message`) : collez un SMS ou un message, FishGuard donne le verdict, surligne les passages suspects et explique chacun (code demandé, faux transfert, fausse administration, lien, urgence…). `/api/analyze` renvoie aussi `indicators`, `segments` et `advice`.
- **Signalement communautaire** (`/signaler`) : liens, numéros et SMS signalés par les utilisateurs ; confirmés par 3 comptes différents ou par la modération (`/admin/signalements`), ils forment une liste noire locale que toutes les analyses consultent. API : `POST /api/signalements`, `GET /api/liste-noire` (appli mobile).
- **Vérificateur de site** (`/check-url`) et **auto-diagnostic de sécurité** (`/security-checkup`) accessibles sans installation
- **Architecture manager/agent** — un moteur central, plusieurs clients légers (navigateur, mobile, email, Outlook), déployable pour un particulier comme pour une entreprise

## Architecture

```
Navigateur (extension)  ─┐
App Android              ─┤
Serveur mail (IMAP)      ─┼──►  MANAGER (Flask) ──► Règles + Forensic + ML ──► SQLite
Outlook (add-in)         ─┘         │
                                     └──► VirusTotal / URLScan.io (à la demande)
```

Un seul point d'entrée API (`/api/analyze`) reçoit du texte (message ou URL) et retourne un score de risque avec les raisons détaillées. Tous les clients l'interrogent de la même façon.

## Stack technique

| Composant | Technologie |
|---|---|
| Backend | Python, Flask, Flask-CORS |
| Machine learning | scikit-learn (TF-IDF + Régression Logistique), pandas |
| Base de données | SQLite |
| Extension navigateur | JavaScript (Manifest V3) |
| Application mobile | Flutter / Dart |
| Module Outlook | Office.js |
| Hébergement | PythonAnywhere |
| Threat intelligence | API VirusTotal, API URLScan.io |

## Installation locale

Prérequis : Python 3.10+

```bash
# 1. Cloner le dépôt
git clone https://github.com/Emmaxxx-04/phishguard-server.git
cd phishguard-server

# 2. Installer les dépendances
pip install -r requirements.txt

# 3. Configurer les variables d'environnement (voir section Configuration)
cp .env.example .env

# 4. (Optionnel) Réentraîner le modèle de messages (model.pkl est fourni)
python train_model.py

# 5. Lancer le serveur
python app.py
```

Le dashboard est accessible sur `http://localhost:5000`.

Diagnostic de l'envoi d'emails : un administrateur (voir `ADMIN_EMAILS`) peut ouvrir `/admin/email` pour voir le transport détecté, le dernier échec et s'envoyer un email de test.

## Configuration

Toutes les clés sensibles se configurent via un fichier `.env` à la racine (jamais en dur dans le code) :

```env
# Surveillance email automatique (optionnel)
IMAP_HOST=imap.gmail.com
IMAP_USER=ton.email.test@gmail.com
IMAP_PASSWORD=xxxx-xxxx-xxxx-xxxx
IMAP_POLL_SECONDS=15

# Envoi d'emails (vérification de compte, mot de passe oublié, invitations, contact)
# Sur Render, utiliser Brevo : l'offre gratuite de Render bloque le SMTP sortant.
BREVO_API_KEY=xkeysib-...             # clé API Brevo (brevo.com, offre gratuite : 300 emails/jour)
EMAIL_FROM=no-reply@fishguard.me      # expéditeur validé chez Brevo (domaine ou adresse)
EMAIL_FROM_NAME=FishGuard
CONTACT_EMAIL=contact@fishguard.me    # reçoit le formulaire "Nous contacter" (défaut : EMAIL_FROM)
APP_BASE_URL=https://fishguard.me     # adresse du site dans les liens envoyés
# Alternative en local : SMTP (ex. Gmail avec mot de passe d'application)
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=
SMTP_PASSWORD=

# Enrichissement Threat Intelligence (optionnel)
VIRUSTOTAL_API_KEY=
URLSCAN_API_KEY=

# Offre entreprise
ADMIN_EMAILS=moi@exemple.com          # comptes qui valident les paliers (/admin/entreprises)
SALES_EMAIL=ventes@exemple.com        # reçoit les demandes d'abonnement (défaut : CONTACT_EMAIL)
FEDAPAY_SECRET_KEY=sk_sandbox_...    # paiement en ligne des paliers (Flooz, T-Money, carte) ; sans clé en production : demande de rappel
FEDAPAY_ENV=sandbox                  # "live" une fois le compte marchand validé
# Webhook FedaPay à déclarer : https://fishguard.me/paiement/webhook

# Pages juridiques (/mentions-legales, /confidentialite, /conditions)
# Tant qu'une valeur manque, la page affiche "[à compléter]" en rouge.
LEGAL_EDITOR_NAME=                    # nom de l'entrepreneur ou raison sociale
LEGAL_STATUS=                         # forme juridique (entreprise individuelle, SARL...)
LEGAL_ADDRESS=
LEGAL_RCCM=
LEGAL_NIF=
LEGAL_DIRECTOR=                       # directeur de la publication
LEGAL_EMAIL=                          # contact public
LEGAL_PHONE=
LEGAL_DPO_EMAIL=                      # contact données personnelles (défaut : LEGAL_EMAIL)
LEGAL_IPDCP_REF=                      # récépissé ou autorisation de l'IPDCP
LEGAL_HOST=Render Services, Inc.      # hébergeur de l'application
LEGAL_DB_HOST=                        # hébergeur de la base de données
LEGAL_HOSTING_REGION=                 # ex. Union européenne (Francfort)
LEGAL_TAX_MENTION=                    # ex. "hors taxes" ou "TVA non applicable"
RETENTION_DAYS=90                     # durée de conservation du texte des analyses

# Sécurité (optionnel)
TRUSTED_PROXY_HOPS=                   # nb de proxys de confiance devant l'app (IP non falsifiable pour la limitation de débit)
```

- Clé VirusTotal gratuite : https://www.virustotal.com/gui/join-us
- Clé URLScan.io gratuite : https://urlscan.io/user/signup

Sans ces clés, l'application fonctionne normalement — l'enrichissement externe affiche simplement un message "non configuré" au lieu de planter.

## Structure du projet

```
phishguard-server/
├── app.py                 # serveur Flask, routes, base de données
├── analyzer.py             # moteur de scoring (règles + ML)
├── urlintel.py              # forensic URL/domaine (typosquatting, domaines aléatoires...)
├── threat_intel.py          # intégrations VirusTotal / URLScan.io
├── train_model.py           # entraînement du modèle ML
├── data/
│   ├── dataset.csv          # exemples FishGuard (non-régression)
│   ├── togo_messages.csv    # scénarios d'arnaques et messages légitimes togolais
│   ├── messages_benchmark.csv  # jeu de messages complet (train/test)
│   └── url_dataset.csv.gz   # ~105 000 domaines (train/valid/test/externe)
├── templates/
│   ├── dashboard.html        # tableau de bord principal
│   ├── check_url.html         # vérificateur de site
│   └── security_checkup.html  # auto-diagnostic de sécurité
├── model.pkl                 # modèle ML entraîné
├── requirements.txt
├── Procfile                  # commande de lancement en production
└── runtime.txt                # version Python
```

## API

| Endpoint | Méthode | Description |
|---|---|---|
| `/api/analyze` | POST | Point d'entrée principal — reçoit `{text, channel, sender}`, retourne le score et les raisons |
| `/api/feed` | GET | Historique des analyses, paginé et filtrable (`limit`, `offset`, `channel`, `date`) |
| `/api/stats` | GET | Statistiques globales |
| `/api/campaigns` | GET | Campagnes de phishing coordonnées détectées |
| `/api/feedback` | POST | Correction manuelle d'une analyse |
| `/api/threat-intel` | POST | Enrichissement VirusTotal à la demande |
| `/api/urlscan` | POST | Enrichissement URLScan.io à la demande |
| `/api/org/usage` | GET | Consommation du mois d'une clé d'organisation (`fgo_…`) |

## Espace Entreprise

Dans la même application (`/entreprise`), une organisation (banque, IMF, PME, école) :

- invite ses membres par email (rôles propriétaire, administrateur, membre) ;
- voit le tableau de bord des menaces de son équipe sur 30 jours (comptages, canaux, domaines piégés), **jamais le contenu des messages** ;
- crée des clés API `fgo_…` (stockées hachées, affichées une seule fois) pour brancher FishGuard sur sa passerelle SMS, sa messagerie ou son SIEM. Chaque appel est compté ; au-delà du quota du palier, l'API répond `429`. Les en-têtes `X-FishGuard-Usage` et `X-FishGuard-Quota` indiquent la consommation ;
- demande un changement de palier ; l'équipe FishGuard encaisse (Mobile Money ou virement) puis active le palier dans `/admin/entreprises`.

Les paliers (Corail, Silure, Caviar, Enterprise), leurs quotas et leurs prix sont regroupés dans `plans.py`.

## Clients

- **Extension Chrome/Edge** — scan automatique de Gmail + blocage de lien sur tous les sites
- **Application Android** (Flutter) — écoute les SMS entrants
- **Module Outlook** (Office.js) — construit et testé côté serveur ; installation dépendante des droits admin du tenant Microsoft 365
- **Poller IMAP** — intégré au serveur, surveille une boîte mail automatiquement

Le code de ces clients se trouve dans des dossiers séparés du projet complet (non inclus dans ce dépôt serveur).

## Tests

Les tests automatiques (moteur d'analyse + sécurité de l'application) tournent à chaque pull request via GitHub Actions (`.github/workflows/tests.yml`). En local, il faut une base Postgres jetable :

```bash
pip install -r requirements.txt -r requirements-dev.txt
createdb fishguard_test
DATABASE_URL=postgresql://postgres@localhost:5432/fishguard_test pytest -q
```

## Qualité de détection

Les performances sont mesurées sur des données publiques jamais vues à l'entraînement : voir [benchmarks/RESULTS.md](benchmarks/RESULTS.md). En résumé (décembre 2026) : sur 1 085 messages de test, 94 % des arnaques sont détectées avec 0,4 % de fausses alertes (F1 0,96) ; sur près de 20 000 domaines de test, 70 % des domaines de phishing sont reconnus à leur seul nom, avec 0,8 % de fausses alertes.

```bash
python benchmarks/evaluate.py          # mesurer
python train_model.py                  # réentraîner le modèle de messages
python benchmarks/train_url_model.py   # réentraîner le modèle de domaines
```

Sources et licences des données : [data/SOURCES.md](data/SOURCES.md).

## Sécurité et vie privée

- En production (Render), `SECRET_KEY` est **obligatoire** : l'application refuse de démarrer sans elle.
- Le texte des pages visitées, envoyé par l'extension pour l'analyse, n'est **jamais enregistré** : seule l'URL est conservée.
- Connexion, inscription et mot de passe oublié sont limités en nombre de tentatives ; les requêtes modifiantes venant d'un autre site sont refusées (anti-CSRF) ; `?next=` n'accepte que des chemins internes.
- L'enrichissement VirusTotal / URLScan exige un compte et est limité par utilisateur.
- Les analyses (`/api/analyze*`), le changement d'email ou de mot de passe, le renvoi de l'email de vérification et le formulaire de contact sont aussi plafonnés (réponse 429 avec `Retry-After`).
- Changer ou réinitialiser son mot de passe déconnecte les autres appareils ; le bouton « Déconnecter tous mes appareils » (Réglages) révoque toutes les sessions.
- Les liens de vérification et de réinitialisation ne sont stockés qu'en empreinte SHA-256.
- En-têtes : Content-Security-Policy, Permissions-Policy, Cross-Origin-Opener-Policy, `Cache-Control: no-store` sur les pages personnelles et l'API, HSTS en production.
- Les journaux ne contiennent ni adresse email complète ni expéditeur des mails surveillés.

Le jeu de données (`data/dataset.csv`) sert aussi de suite de non-régression : chaque exemple doit être correctement classé après toute modification du moteur.

## Feuille de route

- Vue "entreprise" — regrouper les alertes de plusieurs employés sur un même tableau de bord
- Threat Graph — visualisation des campagnes et infrastructures liées
- Élargissement du corpus d'entraînement avec des signalements réels
- Intégration Outlook validée en environnement sans restriction administrative

---

**Équipe PhishGuard** — JPOPE 2026

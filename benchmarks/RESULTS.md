# Résultats de détection

Mesurés avec `python benchmarks/evaluate.py`. « Détecté » = classé SUSPECT ou PHISHING.

## v3.1 (3 décembre 2026) : imitations ouest-africaines et faux positifs des labos

Nouveau banc d'essai `benchmarks/westafrica_domains.csv` (`build_westafrica_benchmark.py`) : les faux domaines sont générés par **dnstwist**, un outil indépendant de FishGuard, à partir des vrais domaines de 19 marques et services de la région (TMoney, Flooz, Togocom, Moov Africa, Ecobank, Orabank, UBA, Wave, Orange CI, MTN CM, CNSS, OTR, CEET, Service public, Novissi, BCEAO, République togolaise, Jumia, Gozem).

| Catégorie | Domaines | Avant | Après |
|---|---|---|---|
| Faux domaines **réels** relevés au Cameroun (faux ministère, faux bit.ly, faux placement) | 7 | 1 détecté (14 %) | **4 détectés (57 %)** |
| Fautes de frappe (`tmonay.tg`, `cnsr.tg`, `otr7.tg`) | 228 | 31,6 % | **90,4 %** |
| Nom + mot d'appât (`tmoney-bonus.com`, `ceettg.tg`, `mtn-momo.cm`) | 228 | 35,1 % | **100 %** |
| Lettres d'un autre alphabet (punycode) | 38 | 100 % | 100 % |
| **Fausses alertes** : sites officiels de la région et leurs sous-domaines | 118 | 3,4 % | **0 %** |
| **Fausses alertes** : labos de formation (PortSwigger, TryHackMe, Fortinet, Hack The Box, Hackviser, Root-Me) | 67 | 67,2 % | **0 %** |

Sur les bancs généraux, rien ne se dégrade : 19 878 domaines v3 (rappel 70,3 % → 70,4 %, fausses alertes 0,8 % → 0,7 %), jeu v2 (73,0 % → 73,1 %, 0,6 % → 0,6 %), petits sites inconnus (1,3 % → 1,2 %), messages inchangés (F1 0,96). Sur **37 700 domaines légitimes** contrôlés un par un (tests v2 et v3, validation, 10 000 petits sites), **aucune nouvelle fausse alerte** et 38 fausses alertes en moins.

Ce qui a changé (`urlintel.py`) :
- **imitations de marques** : tirets et chiffres déguisés neutralisés (`t-money-tg.com`, `t0gocom.tg`) ; nouvelles marques (Yas, Mixx, MTN, MoMo, Orange Money, Wave, CNSS, CEET, TdE, Novissi, BCEAO, Jumia, Gozem…) ; un nom court (`mtn`, `otr`, `cnss`) n'est reconnu que collé ou associé à un mot d'appât (`promo`, `bonus`, `tg`, `money`…), ou comme faute de frappe sous l'extension nationale (`.tg`, `.cm`…) ;
- **sites officiels régionaux reconnus** : `orange.ci`, `moov-africa.bj`, `mtn.com.gh`… ne sont plus pris pour des imitations ;
- **mots ordinaires protégés** : `emoney`, `changemoney`, `mtv.fr`, `orange-business.com` ne sont plus confondus avec une marque ;
- **faux sites gouvernementaux** : « gouv », « gov », « ministere » dans un nom hors des extensions réservées (`min-midt-gov.net`, `service-public-gouv-tg.com`) ou extension déformée (`novissi.gouf.tg`) ;
- **faux raccourcisseurs** : `bit-ely.com` imite bit.ly ;
- **identifiants techniques ignorés** : un sous-domaine généré par une machine (32 caractères hexadécimaux, adresse IP écrite avec des tirets) n'est plus jugé ; seul le reste du nom compte. Ce n'est pas une liste blanche : `10-10-1-1.tmoney-bonus-verif.com` reste signalé, et les hébergeurs gratuits (`pub-<hex>.r2.dev`) sont toujours jugés en entier.

Limites :
- les faux domaines sont générés : ils mesurent la protection des marques **connues** de FishGuard. Une marque absente de la liste n'est protégée que par le modèle général ;
- 3 des 7 faux domaines réels restent non détectés : `minmidtcm.com`, `minmidtcam.com`, `ministryofminescm.com` (abréviation d'un ministère camerounais, sans mot « gouv ») ;
- les fautes de frappe sur `wave.com` ne sont pas signalées (`waver.com`, `wava.com` sont de vrais mots) ;
- les fausses alertes de la région ont été vérifiées sur 118 adresses officielles seulement.

---

## v3 (1er décembre 2026)

Mesurés avec `python benchmarks/evaluate.py` sur des données **jamais vues à l'entraînement** (split `test`).
« Détecté » = classé SUSPECT ou PHISHING. « Avant » = version v2 de novembre 2026 (PR #3), mesurée sur exactement les mêmes données.

## En une phrase pour le jury

FishGuard est maintenant entraîné sur **environ 82 000 domaines réels et 4 600 messages réels ou issus de scénarios togolais**, et mesuré sur **plus de 25 000 domaines et 1 085 messages jamais vus**. Sur les messages, le score F1 passe de **0,32 à 0,96** ; sur les liens, les fausses alertes sont divisées par **5** (4,3 % → 0,8 %) tout en détectant **plus** de phishing (65,5 % → 70,3 %).

## Messages (SMS, WhatsApp, emails) — 1 085 messages de test, dont 177 arnaques

| Jeu de test | Messages | Rappel avant → après | Fausses alertes avant → après | F1 avant → après |
|---|---|---|---|---|
| **Tous** | 1 085 | 20,9 % → **93,8 %** | 2,1 % → **0,4 %** | 0,32 → **0,96** |
| Scénarios togolais (Flooz, TMoney, CEET, Novissi…) ¹ | 49 | 70,8 % → **100 %** | 44,0 % → **4,0 %** | 0,65 → **0,98** |
| SMS anglais réels (UCI) | 979 | 3,0 % → **94,1 %** | 0,7 % → **0,2 %** | 0,06 → **0,96** |
| Jeu v2 : Cameroun réel + FishGuard | 57 | 88,9 % → 83,3 % | 5,1 % → **2,6 %** | 0,89 → 0,88 |

¹ Rédigés par l'équipe à partir de schémas d'arnaques connus au Togo, séparés du jeu d'entraînement mais écrits par les mêmes personnes : **chiffres indicatifs**. Ils montrent surtout le problème corrigé : l'ancien modèle signalait **44 %** des messages légitimes togolais (reçus de transfert Flooz, codes OTP, promos opérateurs, tontine).

Ce qui a changé :
- **5 675 messages** au lieu de 323 : SMS Spam Collection (5 574 SMS anglais réels, UCI) et 192 messages togolais (arnaques et vrais formats légitimes : reçus de transfert, codes de vérification, promos Togocom/Moov, factures CEET/TdE, tontine, école) ;
- modèle : mots **et** morceaux de caractères (résiste aux fautes et au langage SMS) ; le réglage est choisi par validation croisée sur l'entraînement uniquement (F1 0,85 ± 0,04 hors SMS anglais) ;
- un scénario d'arnaque connu (« envoyé par erreur, renvoie-moi », fausse administration qui demande de rappeler) reste toujours au moins SUSPECT, même si le modèle statistique hésite ;
- un code de vérification qui « expire dans 5 minutes » accompagné de « ne le partagez jamais » n'est plus vu comme de l'urgence ;
- les explications affichées à l'utilisateur ne citent que des mots lisibles.

Sur le jeu v2 (57 messages), la différence tient à **un seul message** dans chaque sens : une arnaque camerounaise de plus est manquée (« MTN offre 10 000 FCFA… code #237# »), une fausse alerte de moins.

## Liens et domaines

| Jeu de test | Domaines | Rappel avant → après | Précision avant → après | Fausses alertes avant → après |
|---|---|---|---|---|
| **v3 : 19 878 domaines** (8 909 phishing, 10 969 légitimes dont sous-domaines réels) | 19 878 | 65,5 % → **70,3 %** | 92,5 % → **98,6 %** | 4,3 % → **0,8 %** |
| v2 : 2 920 domaines (novembre) | 2 920 | 67,8 % → **73,0 %** | 99,3 % → 98,7 % | 0,3 % → 0,6 % |
| Phishing d'une **autre source** (Blocklist Project) | 5 000 | 23,6 % → 24,4 % | — | — |
| 3 000 petits sites légitimes inconnus (rangs 300k–1M) | 3 000 | — | — | 1,3 % → 1,3 % |

Ce qui a changé :
- **~82 000 domaines d'entraînement** au lieu de ~11 700 : 45 000 domaines de phishing actifs (Phishing.Database), 40 000 sites légitimes, et **15 000 vrais sous-domaines** de sites populaires (Cisco Umbrella, liste du jour). La v2 fabriquait ces sous-domaines avec des préfixes inventés, ce qui faisait croire au modèle que `accounts.<site>.com` était normal pour n'importe quel site ; sur des sous-domaines réels, elle donnait 4,3 % de fausses alertes ;
- nouvelles caractéristiques : hébergeur gratuit (`*.pages.dev`, `*.weebly.com`, `*.duckdns.org`…), longueur du plus long mot, suites de chiffres, voyelles, lettres répétées ;
- les seuils du modèle ne sont plus fixés à la main : ils sont choisis sur un jeu de validation séparé pour viser 0,3 % de fausses alertes (seuil fort) et 2 % (seuil faible), et sont enregistrés avec le modèle.

## Limites (à dire honnêtement)

- **Un nom de domaine ne dit pas tout.** Sur le phishing d'une autre source, un quart seulement est reconnu au seul nom : beaucoup sont des sites légitimes piratés (`dinosseafood.com`) dont le nom est parfaitement normal. Pour ceux-là, il faut les listes de menaces (`threat_intel.py`) ou l'analyse de la page, pas le nom.
- Environ 1 % des petits sites légitimes inconnus sont signalés SUSPECT (jamais PHISHING sur ce seul critère), surtout des blogs sur hébergeurs gratuits (`*.blogspot.com`, `*.weebly.com`).
- Le jeu réel francophone reste **petit** (57 messages de test). Les scénarios togolais sont rédigés. Priorité : collecter de vrais SMS d'arnaque togolais (signalements des utilisateurs, partenariat ANPC), puis refaire `build_messages_dataset.py`.
- Les SMS anglais UCI datent des années 2000–2010 (Royaume-Uni, Singapour) : ils apprennent bien les faux gains et numéros surtaxés, moins les arnaques Mobile Money en anglais du Ghana ou du Nigeria.
- Une arnaque sans aucun mot d'argent ni lien (« ils m'ont demandé d'appeler un numéro… ») reste difficile.

## Reproduire

```bash
# 1. Télécharger les sources (voir data/SOURCES.md) dans un dossier, puis :
python benchmarks/build_url_dataset.py DOSSIER          # -> data/url_dataset.csv.gz
python benchmarks/build_messages_dataset.py stop-arnaque-237/data/messages.csv sms.tsv
# 2. Entraîner
python benchmarks/train_url_model.py                     # -> url_model.pkl
python train_model.py                                    # -> model.pkl
# 3. Mesurer
TOP1M_CSV=mozilla-top1m.csv python benchmarks/evaluate.py
```

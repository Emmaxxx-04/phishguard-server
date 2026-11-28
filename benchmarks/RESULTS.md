# Résultats de détection — novembre 2026

Mesurés avec `python benchmarks/evaluate.py` sur des données **jamais vues à l'entraînement** (split `test`).
« Détecté » = classé SUSPECT ou PHISHING.

## Liens et domaines (2 920 domaines : 1 172 phishing, 1 748 légitimes)

| | Avant (v1) | Après | 
|---|---|---|
| Phishing détecté (rappel) | 10,6 % | **67,8 %** |
| Précision des alertes | 62,9 % | **99,3 %** |
| Fausses alertes (sites connus) | 4,2 % | **0,3 %** |
| Fausses alertes (3 000 sites légitimes peu connus, rangs 300k à 1M) | 1,3 % | 1,3 % |

Ce qui a changé :
- correction de la détection de typosquatting, qui comparait le premier sous-domaine aux marques (« mail » ressemblait à « gmail », « app » à « apple ») et trouvait les marques courtes au milieu d'autres mots (« uba » dans « rubart ») ;
- nouveau modèle de domaine (`url_model.py`) : n-grammes de caractères + caractéristiques structurelles, entraîné sur ~11 700 domaines réels. Il ne regarde que le nom de domaine, donc fonctionne sur chaque lien sans requête réseau.

## Messages (SMS, WhatsApp, emails) — 57 messages de test, dont 18 arnaques

| | Avant (v1) | Après |
|---|---|---|
| Arnaques détectées (rappel) | 33,3 % | **88,9 %** |
| Précision des alertes | 100 % | 88,9 % |
| Fausses alertes | 0 % | 5,1 % (2 sur 39) |
| F1 | 0,50 | **0,89** |

Le modèle seul obtient un F1 de 0,81 ± 0,06 en validation croisée sur 5 plis.

Ce qui a changé :
- modèle réentraîné sur 266 messages réels (au lieu de 70 rédigés à la main), en français et en anglais ;
- les règles ignoraient les accents (« immédiatement » ne déclenchait pas « immediatement ») ;
- nouvelles règles : transfert « envoyé par erreur », faux sondages et anniversaires de marques, recrutements massifs, fausse administration demandant de rappeler un numéro (cas réel reçu au Togo), versions anglaises ;
- les messages de sécurité des opérateurs (« ne partagez jamais votre code », « Do not share this OTP ») et les codes de vérification reçus ne sont plus signalés.

## Limites (à dire honnêtement aux clients)

- **Le jeu de test de messages est petit** (57 messages). Les chiffres varient de plusieurs points d'un échantillon à l'autre. Priorité : collecter de vrais SMS d'arnaque togolais (signalements des utilisateurs, partenariat ANPC).
- Les messages viennent surtout du Cameroun ; le vocabulaire togolais (Flooz, TMoney) est encore peu représenté.
- En français, 2 des 9 messages légitimes du test sont signalés SUSPECT de justesse (score 0,32 et 0,33) : une confirmation de vol et une collecte d'école par Flooz. En anglais, seule la moitié des arnaques est détectée. Il faut plus d'exemples dans les deux cas.
- Le modèle de domaine juge un nom de domaine, pas la page. Environ 1 % des petits sites légitimes inconnus sont signalés SUSPECT (jamais PHISHING sur ce seul critère).
- La liste de domaines légitimes date de 2016 ; une liste plus récente (Tranco) améliorerait le modèle.

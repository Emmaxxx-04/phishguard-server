# Sources des données

## `dataset.csv`
Exemples de messages rédigés par l'équipe FishGuard (contexte Togo, Mobile Money).

## `togo_messages.csv`
192 messages rédigés par l'équipe FishGuard (décembre 2026) à partir de schémas d'arnaques connus au Togo (faux transfert « par erreur » Flooz/TMoney, faux agent qui demande le code secret, faux programme Novissi, fausse coupure CEET, faux recrutement, faux colis, faux prêt…) et de vrais formats de messages légitimes (reçus de transfert, codes de vérification, promos Togocom et Moov Africa, factures CEET/TdE, tontine, école). Les numéros de téléphone sont inventés. Le split `test` (49 messages) n'est jamais utilisé à l'entraînement.

## `messages_benchmark.csv`
Assemblé par `benchmarks/build_messages_dataset.py` à partir de `dataset.csv`, `togo_messages.csv` et de :

> **Stop Arnaque 237: Cameroon Scam Reports Dataset.** https://github.com/kadian-arch/stop-arnaque-237
> Licence : Creative Commons Attribution 4.0 International (CC BY 4.0).

Vrais messages d'arnaque signalés au Cameroun et vrais messages légitimes d'opérateurs et de banques, anonymisés par leurs auteurs. Seuls les messages « verbatim » (le message lui-même, pas un récit) sont repris, avec le découpage train/test proposé par les auteurs. Modification apportée : sélection de colonnes et fusion avec les autres sources.

> **SMS Spam Collection v.1.** Tiago A. Almeida et José María Gómez Hidalgo, UCI Machine Learning Repository. https://archive.ics.uci.edu/dataset/228/sms+spam+collection
> Licence : Creative Commons Attribution 4.0 International (CC BY 4.0).

5 574 SMS anglais réels (747 spams). Copie utilisée : https://raw.githubusercontent.com/justmarkham/pycon-2016-tutorial/master/data/sms.tsv. Modification apportée : découpage train/test 80/20 fixe par empreinte du texte, étiquette `spam` → arnaque.

## `url_dataset.csv.gz`
Construit par `benchmarks/build_url_dataset.py` (décembre 2026) à partir de :

- **Phishing.Database** (Mitchell Krog), licence MIT, `phishing-domains-ACTIVE.txt` : https://github.com/mitchellkrogza/Phishing.Database (45 000 domaines de phishing actifs) ;
- liste **top 1M** archivée par Mozilla cipherscan : https://github.com/mozilla/cipherscan (rangs 1 à 300 000 seulement, 40 000 domaines légitimes) ;
- **Cisco Umbrella Popularity List** (liste gratuite publiée par Cisco) : https://s3-us-west-1.amazonaws.com/umbrella-static/index.html (15 000 sous-domaines de sites populaires) ;
- **Blocklist Project**, liste `phishing.txt`, licence Unlicense : https://github.com/blocklistproject/Lists (5 000 domaines servant uniquement de test externe) ;
- une liste de domaines institutionnels et de services d'Afrique de l'Ouest, ajoutée à la main.

Non utilisée : le flux communautaire OpenPhish, réservé à un usage non commercial.

## `../benchmarks/url_benchmark.csv`
Jeu v2 (novembre 2026), conservé pour comparer avant/après. Construit par `benchmarks/build_url_benchmark.py` à partir de Phishing.Database, de la liste Mozilla et de la liste locale.

## `../benchmarks/westafrica_domains.csv`
Construit par `benchmarks/build_westafrica_benchmark.py` (décembre 2026) :

- faux domaines générés par **dnstwist** (licence Apache 2.0, https://github.com/elceef/dnstwist) à partir des domaines officiels de 19 marques et services d'Afrique de l'Ouest, en écartant tout domaine présent dans les listes Umbrella et Mozilla ;
- 7 faux domaines réels relevés dans **Stop Arnaque 237** (CC BY 4.0), fichiers `details/public_alerts.csv` et `details/reports.csv` ;
- 59 domaines officiels de la région (banques, opérateurs, administrations, médias, universités) et leurs sous-domaines, listés à la main ;
- adresses de labos de formation en cybersécurité, au format réel des plateformes, avec des identifiants aléatoires.

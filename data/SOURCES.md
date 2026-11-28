# Sources des données

## `dataset.csv`
Exemples de messages rédigés par l'équipe FishGuard (contexte Togo, Mobile Money).

## `messages_benchmark.csv`
Assemblé par `benchmarks/build_messages_dataset.py` à partir de `dataset.csv` et de :

> **Stop Arnaque 237: Cameroon Scam Reports Dataset.** https://github.com/kadian-arch/stop-arnaque-237
> Licence : Creative Commons Attribution 4.0 International (CC BY 4.0).

Vrais messages d'arnaque signalés au Cameroun et vrais messages légitimes d'opérateurs et de banques, anonymisés par leurs auteurs. Seuls les messages « verbatim » (le message lui-même, pas un récit) sont repris, avec le découpage train/test proposé par les auteurs. Modification apportée : sélection de colonnes et fusion avec `dataset.csv`.

## `../benchmarks/url_benchmark.csv`
Construit par `benchmarks/build_url_benchmark.py` à partir de :

- **Phishing.Database** (Mitchell Krog), licence MIT : https://github.com/mitchellkrogza/Phishing.Database (domaines de phishing actifs) ;
- liste **top 1M** archivée par Mozilla cipherscan : https://github.com/mozilla/cipherscan (domaines légitimes) ;
- une courte liste de domaines institutionnels et de services d'Afrique de l'Ouest, ajoutée à la main.

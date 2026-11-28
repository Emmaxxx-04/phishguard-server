"""
Construit un banc d'essai de DOMAINES (phishing vs legitimes) a partir de
sources publiques, pour mesurer la detection d'URL de FishGuard.

Sources :
- Phishing : Phishing.Database (Mitchell Krog, licence MIT), domaines actifs
  https://github.com/mitchellkrogza/Phishing.Database
- Legitimes : liste top 1M (classement Alexa archive par Mozilla cipherscan)
  https://github.com/mozilla/cipherscan

On compare des domaines (et non des URL completes) pour eviter un biais :
les URL de phishing ont des chemins longs, les pages d'accueil legitimes non.

Usage : python benchmarks/build_url_benchmark.py PHISH_DOMAINS.txt TOP1M.csv
Produit benchmarks/url_benchmark.csv (domain,label,split).
"""
import csv
import random
import sys

random.seed(2026)
phish_path, top_path = sys.argv[1], sys.argv[2]

top = []
with open(top_path) as f:
    for row in csv.reader(f):
        top.append(row[1].strip().lower())
top_set = set(top)

phish = []
with open(phish_path) as f:
    for line in f:
        d = line.strip().lower()
        if d and not d.startswith("#") and d not in top_set and "." in d:
            phish.append(d)

phish = random.sample(phish, 6000)
legit = random.sample(top[:10000], 2000) + random.sample(top[10000:300000], 4000)
legit = [d for d in legit if d not in set(phish)]

# La liste legitime ne contient que des domaines "nus" (google.com), alors que
# la navigation reelle passe par des sous-domaines (accounts.google.com,
# mail.orange.ci...). Sans correction, un modele apprendrait "sous-domaine =
# phishing". On ajoute donc des sous-domaines courants de domaines legitimes.
PREFIXES = ["mail", "web", "app", "login", "accounts", "account", "secure", "my", "portal",
            "auth", "support", "m", "online", "services", "id", "pay", "client", "espace-client"]
legit += [f"{random.choice(PREFIXES)}.{d}" for d in random.sample(legit, 2500)]

# Domaines institutionnels et de services d'Afrique de l'Ouest, absents de la
# liste mondiale : evite que des sites legitimes locaux paraissent "inconnus".
LOCAL_LEGIT = [
    "gouv.tg", "service-public.gouv.tg", "numerique.gouv.tg", "presidence.gouv.tg", "finances.gouv.tg",
    "otr.tg", "togocom.tg", "tmoney.tg", "moov-africa.tg", "univ-lome.tg", "univ-kara.tg",
    "republiquetogolaise.com", "republicoftogo.com", "togofirst.com", "bceao.int", "boad.org",
    "ecobank.com", "orabank.net", "uba.tg", "brvm.org", "anpc.tg", "arcep.tg", "laposte.tg",
    "orange.ci", "orange.sn", "orange.ml", "orange.bf", "orange.cm", "mtn.cm", "mtn.ci", "mtn.bj",
    "moov-africa.bj", "moov-africa.ci", "wave.com", "jumia.ci", "jumia.com.ng", "gouv.ci", "gouv.sn",
    "gouv.bj", "gouv.fr", "service-public.fr", "impots.gouv.fr", "ameli.fr", "caf.fr", "laposte.fr",
    "afreximbank.com", "afdb.org", "ipnetinstitute.com", "fishguard.me",
]
legit += LOCAL_LEGIT + [f"{random.choice(PREFIXES)}.{d}" for d in LOCAL_LEGIT]

rows = [(d, 1) for d in phish] + [(d, 0) for d in legit]
random.shuffle(rows)
with open("benchmarks/url_benchmark.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["domain", "label", "split"])
    for i, (d, y) in enumerate(rows):
        w.writerow([d, y, "test" if i % 5 == 0 else "train"])
print(f"{len(phish)} phishing, {len(legit)} legitimes")

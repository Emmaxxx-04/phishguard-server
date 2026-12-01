"""
Construit le jeu de donnees de DOMAINES v3 (phishing vs legitimes) utilise
pour entrainer et mesurer le modele de domaine (url_model.py).

Sources (toutes publiques, licences compatibles avec un usage commercial) :
- Phishing : Phishing.Database (Mitchell Krog), licence MIT,
  phishing-domains-ACTIVE.txt  https://github.com/mitchellkrogza/Phishing.Database
- Legitimes :
  * liste top 1M archivee par Mozilla cipherscan (classement Alexa, sites web)
    https://github.com/mozilla/cipherscan  -> rangs 1 a 300 000 seulement ;
    les rangs 300 000+ restent reserves au test "petits sites inconnus" ;
  * Cisco Umbrella Popularity List (classement DNS du jour)
    https://s3-us-west-1.amazonaws.com/umbrella-static/index.html
    -> uniquement les SOUS-DOMAINES de sites populaires (accounts.google.com,
    gw.in.naver.com...), qui manquaient a la v2 (elle les fabriquait avec des
    prefixes inventes) ;
  * domaines institutionnels et de services d'Afrique de l'Ouest (ajout manuel).
- Test externe : Blocklist Project, liste "phishing" (licence Unlicense)
  https://github.com/blocklistproject/Lists -> uniquement les domaines ABSENTS
  de Phishing.Database : mesure si le modele generalise a une autre source.

Garanties anti-triche :
- aucun domaine du jeu de test v2 (benchmarks/url_benchmark.csv, split test)
  n'est utilise a l'entrainement : la comparaison avant/apres reste honnete ;
- un domaine present a la fois dans une liste legitime et une liste de
  phishing est ecarte (etiquette ambigue) ;
- les variantes d'un meme domaine (paypal-secure1.x / paypal-secure2.x)
  tombent toujours dans le meme split.

Usage :
  python benchmarks/build_url_dataset.py DOSSIER_TELECHARGEMENTS
    (contient pd-domains-active.txt, mozilla-top1m.csv, umbrella-top1m.csv,
     blp-phishing.txt)
Produit data/url_dataset.csv.gz (domain,label,source,split) avec split dans
train / valid / test / external.
"""
import csv
import gzip
import hashlib
import os
import random
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from url_model import normalize_domain  # noqa: E402

random.seed(2026)
dl = sys.argv[1]

N_PHISH = 45000
N_MOZILLA = 40000
N_UMBRELLA_SUB = 15000

LOCAL_LEGIT = [
    "gouv.tg", "service-public.gouv.tg", "numerique.gouv.tg", "presidence.gouv.tg", "finances.gouv.tg",
    "otr.tg", "togocom.tg", "tmoney.tg", "moov-africa.tg", "univ-lome.tg", "univ-kara.tg",
    "republiquetogolaise.com", "republicoftogo.com", "togofirst.com", "bceao.int", "boad.org",
    "ecobank.com", "orabank.net", "uba.tg", "ubagroup.com", "brvm.org", "anpc.tg", "arcep.tg", "laposte.tg",
    "orange.ci", "orange.sn", "orange.ml", "orange.bf", "orange.cm", "mtn.cm", "mtn.ci", "mtn.bj",
    "moov-africa.bj", "moov-africa.ci", "wave.com", "jumia.ci", "jumia.com.ng", "gouv.ci", "gouv.sn",
    "gouv.bj", "gouv.fr", "service-public.fr", "impots.gouv.fr", "ameli.fr", "caf.fr", "laposte.fr",
    "afreximbank.com", "afdb.org", "ipnetinstitute.com", "fishguard.me", "cnss.tg", "ceet.tg",
    "tde.tg", "togoport.tg", "lome-airport.com", "sunubank.tg", "coris-bank.com", "bsic.tg",
    "orabank.tg", "ecobank.tg", "nsia.tg", "bia-togo.com", "btci.tg", "cagecfi.com",
    "flooz.tg", "moov-africa.ml", "moov-africa.ne", "orangemoney.ci", "mtn.ng", "wave.sn",
]
LOCAL_PREFIXES = ["www2", "mail", "webmail", "portail", "espace-client", "e-services", "app", "my"]


def key(domain):
    """Cle de regroupement : les variantes numerotees restent ensemble."""
    return hashlib.sha1(re.sub(r"\d+", "#", domain).encode()).hexdigest()


def split_of(domain):
    h = int(key(domain), 16) % 100
    return "test" if h < 20 else "valid" if h < 30 else "train"


def clean(d):
    d = normalize_domain(d)
    if not d or "." not in d or " " in d or d.endswith(".arpa") or len(d) > 120:
        return None
    return d


def read_list(path):
    out = []
    with open(path, encoding="utf-8", errors="ignore") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if line.startswith("0.0.0.0 "):
                line = line.split()[1]
            d = clean(line)
            if d:
                out.append(d)
    return out


def read_ranked(path):
    with open(path, encoding="utf-8", errors="ignore") as f:
        return [d for d in (clean(row[1]) for row in csv.reader(f) if len(row) > 1) if d]


phish_all = set(read_list(os.path.join(dl, "pd-domains-active.txt")))
blp_all = set(read_list(os.path.join(dl, "blp-phishing.txt")))
mozilla = read_ranked(os.path.join(dl, "mozilla-top1m.csv"))
umbrella = read_ranked(os.path.join(dl, "umbrella-top1m.csv"))

mozilla_head = mozilla[:300000]
mozilla_head_set = set(mozilla_head)
popular_parents = set(mozilla[:100000])
legit_any = set(mozilla) | set(umbrella) | set(LOCAL_LEGIT)
bad_any = phish_all | blp_all

old_rows = list(csv.DictReader(open(os.path.join(ROOT, "benchmarks", "url_benchmark.csv"))))
old_test = {normalize_domain(r["domain"]) for r in old_rows if r["split"] == "test"}

# --- Phishing -------------------------------------------------------------
phish_pool = sorted(d for d in phish_all - legit_any - old_test)
phish = random.sample(phish_pool, N_PHISH)

# --- Legitimes ------------------------------------------------------------
moz_pool = [d for d in mozilla_head if d not in bad_any and d not in old_test]
legit = [(d, "mozilla-top300k") for d in random.sample(moz_pool, N_MOZILLA)]


def is_web_subdomain(d):
    labels = d.split(".")
    if len(labels) < 3 or len(labels) > 4:
        return False
    parent2, parent3 = ".".join(labels[-2:]), ".".join(labels[-3:])
    if parent2 not in popular_parents and parent3 not in popular_parents:
        return False
    sub = labels[0]
    digits = sum(c.isdigit() for c in sub)
    # ecarte les noms d'infrastructure (e1234-xyz, ipv4v6, edge...) : on veut
    # des sous-domaines qu'un humain peut recevoir dans un lien.
    return (digits <= 2 and len(sub) <= 20 and parent2 != "googlevideo.com"
            and not re.search(r"(edge|cdn|ipv|dns|ns\d|mx|smtp|static|^sn-|^rr\d)", sub))


umb_pool = [d for d in umbrella if d not in bad_any and d not in old_test
            and d not in mozilla_head_set and is_web_subdomain(d)]
umb_pool = list(dict.fromkeys(umb_pool))
legit += [(d, "umbrella-sousdomaines") for d in random.sample(umb_pool, min(N_UMBRELLA_SUB, len(umb_pool)))]

local = LOCAL_LEGIT + [f"{p}.{d}" for d in LOCAL_LEGIT for p in random.sample(LOCAL_PREFIXES, 2)]
legit += [(d, "afrique-ouest-manuel") for d in local if d not in old_test]

rows = [(d, 1, "phishing-database", split_of(d)) for d in phish]
rows += [(d, 0, src, split_of(d)) for d, src in legit]

# La liste locale sert toujours a l'entrainement (peu nombreuse, essentielle).
rows = [(d, y, s, "train" if s == "afrique-ouest-manuel" else sp) for d, y, s, sp in rows]

# --- Test externe : autre source, jamais vue -------------------------------
used = {r[0] for r in rows}
ext_pool = sorted(d for d in blp_all - phish_all - legit_any - used - old_test)
ext = random.sample(ext_pool, min(5000, len(ext_pool)))
rows += [(d, 1, "blocklistproject", "external") for d in ext]

seen = set()
uniq = []
for r in rows:
    if r[0] not in seen:
        seen.add(r[0])
        uniq.append(r)
random.shuffle(uniq)

out = os.path.join(ROOT, "data", "url_dataset.csv.gz")
with gzip.open(out, "wt", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["domain", "label", "source", "split"])
    w.writerows(uniq)

from collections import Counter  # noqa: E402
c = Counter((r[3], r[1]) for r in uniq)
for split in ("train", "valid", "test", "external"):
    print(f"{split:9s} phishing={c[(split, 1)]:6d}  legitimes={c[(split, 0)]:6d}")
print("ecrit", out, os.path.getsize(out) // 1024, "Ko")

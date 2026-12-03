"""
Banc d'essai OUEST-AFRICAIN pour les liens : imitations des marques et des
administrations que les escrocs utilisent au Togo et dans la region, et
domaines legitimes qui ne doivent JAMAIS etre signales.

Categories (colonne `category`) :
- reel_documente (1) : faux domaines reels releves par les verificateurs
  camerounais (Stop Arnaque 237, CC BY 4.0) : faux ministere, faux
  raccourcisseur, faux site d'investissement ;
- typosquat (1)       : fautes de frappe sur le nom officiel (tmoney.tg ->
  tmonay.tg), generees par l'outil independant dnstwist ;
- combosquat (1)      : nom officiel + mot d'appat (tmoney-bonus.com),
  generes par dnstwist (mode dictionnaire) puis declines sur des extensions
  courantes ;
- homoglyphe (1)      : lettres d'un autre alphabet (punycode), dnstwist ;
- legitime_ouest_afrique (0) : sites officiels reels (banques, operateurs,
  administrations, medias, universites) et leurs sous-domaines ;
- labo_formation (0)  : adresses generees par les plateformes de formation
  en cybersecurite (format reel, identifiants aleatoires).

Les domaines generes qui existent dans les listes de sites populaires
(Umbrella, Mozilla) sont ecartes : ce sont peut-etre de vrais sites.

Usage : python benchmarks/build_westafrica_benchmark.py DOSSIER
  (DOSSIER contient umbrella-top1m.csv et mozilla-top1m.csv)
Produit benchmarks/westafrica_domains.csv (domain,label,category,brand).
"""
import csv
import os
import random
import sys

import dnstwist

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
random.seed(2026)
dl = sys.argv[1]

# Marque -> domaine officiel servant de base aux variantes.
BRANDS = {
    "tmoney": "tmoney.tg", "togocom": "togocom.tg", "flooz": "flooz.tg", "moov-africa": "moov-africa.tg",
    "ecobank": "ecobank.com", "orabank": "orabank.net", "ubagroup": "ubagroup.com", "wave": "wave.com",
    "orange-ci": "orange.ci", "mtn-cm": "mtn.cm", "cnss": "cnss.tg", "otr": "otr.tg", "ceet": "ceet.tg",
    "service-public": "service-public.gouv.tg", "novissi": "novissi.gouv.tg", "bceao": "bceao.int",
    "republiquetogolaise": "republiquetogolaise.com", "jumia": "jumia.com.ng", "gozem": "gozem.co",
}
LURES = ["promo", "bonus", "gain", "cadeau", "secure", "verif", "verification", "service", "client",
         "togo", "tg", "money", "momo", "aide", "inscription", "recrutement", "compte", "login"]
LURE_TLDS = ["com", "net", "online", "site", "info", "xyz", "top", "org"]

REAL_FAKES = ["bit-ely.com", "groq.click", "min-midt-gov.com", "ministryofminescm.com",
              "minmidt-gov.net", "minmidtcam.com", "minmidtcm.com"]

LEGIT = [
    "service-public.gouv.tg", "presidence.gouv.tg", "finances.gouv.tg", "republiquetogolaise.com",
    "republicoftogo.com", "otr.tg", "togocom.tg", "moov-africa.tg", "tmoney.tg", "univ-lome.tg",
    "univ-kara.tg", "cnss.tg", "ceet.tg", "togoport.tg", "arcep.tg", "laposte.tg", "togofirst.com",
    "icilome.com", "savoirnews.net", "togobreakingnews.info", "ecobank.com", "orabank.net",
    "ubagroup.com", "bceao.int", "boad.org", "brvm.org", "flyasky.com", "gozem.co", "gouv.bj",
    "mtn.bj", "moov-africa.bj", "gouv.ci", "orange.ci", "mtn.ci", "moov-africa.ci", "cie.ci",
    "wave.com", "gouv.sn", "orange.sn", "senelec.sn", "mtn.cm", "orange.cm", "link.mtn.cm",
    "cameroon-tribune.cm", "mtn.com.gh", "gtbank.com", "firstbankng.com", "accessbankplc.com",
    "zenithbank.com", "jumia.com.ng", "jumia.ci", "nairaland.com", "jeuneafrique.com", "rfi.fr",
    "africanews.com", "afdb.org", "afreximbank.com", "ecowas.int", "uemoa.int",
]
LEGIT_PREFIXES = ["www", "mail", "portail", "app", "espace-client", "my", "e-services", "webmail"]


def hexid(n):
    return "".join(random.choice("0123456789abcdef") for _ in range(n))


def ip_dash():
    return f"10-10-{random.randint(1, 254)}-{random.randint(1, 254)}"


def lab_hosts():
    out = []
    for _ in range(15):
        out.append(f"{hexid(32)}.web-security-academy.net")            # PortSwigger Academy
        out.append(f"exploit-{hexid(32)}.exploit-server.net")          # PortSwigger, serveur d'exploit
        out.append(f"{ip_dash()}.p.thmlabs.com")                        # TryHackMe, acces web
        out.append(f"192-168-{random.randint(1, 9)}-{random.randint(1, 20)}--{random.randint(10000, 19999)}"
                   f"--{hexid(8)}.fra.labs.training.fortinet.com")      # Fortinet NSE
    out += ["tryhackme.com", "app.hackthebox.com", "academy.hackthebox.com", "app.hackviser.com",
            "www.root-me.org", "portswigger.net", "training.fortinet.com"]
    return out


def read_ranked(path):
    with open(path, encoding="utf-8", errors="ignore") as f:
        return {row[1].strip().lower() for row in csv.reader(f) if len(row) > 1}


popular = read_ranked(os.path.join(dl, "umbrella-top1m.csv")) | read_ranked(os.path.join(dl, "mozilla-top1m.csv"))
official = set(BRANDS.values()) | set(LEGIT)

rows = [(d, 1, "reel_documente", "") for d in REAL_FAKES]
for brand, dom in BRANDS.items():
    f = dnstwist.Fuzzer(dom, dictionary=LURES)
    f.generate()
    by = {}
    for x in f.domains:
        by.setdefault(x["fuzzer"], []).append(x["domain"])

    def ok(d):
        return d not in official and d not in popular and d.split(".")[0] != ""

    typo = [d for k in ("omission", "replacement", "transposition", "insertion", "repetition",
                        "vowel-swap", "hyphenation", "addition", "bitsquatting") for d in by.get(k, []) if ok(d)]
    combo = [d for d in by.get("dictionary", []) if ok(d)]
    # Les escrocs n'achetent pas un .tg : on decline sur des extensions bon marche.
    base_label = combo and [d.rsplit(".", 1)[0] if not d.endswith((".com.ng", ".gouv.tg")) else d.split(".")[0]
                            for d in combo]
    combo += [f"{lab.split('.')[0]}.{random.choice(LURE_TLDS)}" for lab in random.sample(base_label, min(8, len(base_label)))]
    combo = [d for d in dict.fromkeys(combo) if ok(d)]
    homo = [d for d in by.get("homoglyph", []) if ok(d)]
    rows += [(d, 1, "typosquat", brand) for d in random.sample(typo, min(12, len(typo)))]
    rows += [(d, 1, "combosquat", brand) for d in random.sample(combo, min(12, len(combo)))]
    rows += [(d, 1, "homoglyphe", brand) for d in random.sample(homo, min(2, len(homo)))]

rows += [(d, 0, "legitime_ouest_afrique", "") for d in LEGIT]
rows += [(f"{random.choice(LEGIT_PREFIXES)}.{d}", 0, "legitime_ouest_afrique", "") for d in LEGIT]
rows += [(d, 0, "labo_formation", "") for d in lab_hosts()]

seen = set()
rows = [r for r in rows if not (r[0] in seen or seen.add(r[0]))]
with open(os.path.join(ROOT, "benchmarks", "westafrica_domains.csv"), "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["domain", "label", "category", "brand"])
    w.writerows(rows)

from collections import Counter  # noqa: E402
for k, v in sorted(Counter(r[2] for r in rows).items()):
    print(f"{k:24s} {v}")

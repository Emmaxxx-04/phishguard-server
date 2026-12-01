"""
Modele de detection de domaines de phishing (FishGuard).

Ne regarde que le NOM DE DOMAINE (jamais le contenu de la page), ce qui le
rend utilisable sur chaque lien clique, sans requete reseau supplementaire.
Combine :
- des n-grammes de caracteres du domaine (motifs comme "secure-", "-verif",
  "login", suites de chiffres, sous-domaines d'hebergeurs gratuits...) ;
- des caracteristiques structurelles (longueur, chiffres, tirets, profondeur
  de sous-domaines, entropie, TLD a risque, marque connue hors de son domaine).

Entraine par benchmarks/train_url_model.py, sauvegarde dans url_model.pkl.
"""
import math
import os
import pickle
import re

import numpy as np
from scipy.sparse import hstack, csr_matrix

URL_MODEL_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "url_model.pkl")

RISKY_TLDS = {
    "tk", "ml", "ga", "cf", "gq", "xyz", "top", "info", "click", "link", "work", "loan", "win",
    "buzz", "cyou", "surf", "rest", "cfd", "sbs", "icu", "mom", "live", "online", "site", "shop",
    "store", "app", "vip", "support", "help", "monster", "beauty", "lol", "quest", "bond",
}
BRAND_WORDS = [
    "tmoney", "flooz", "moov", "togocom", "ecobank", "orabank", "uba", "mtn", "orange", "wave",
    "paypal", "apple", "icloud", "microsoft", "office", "outlook", "netflix", "amazon", "facebook",
    "instagram", "whatsapp", "google", "gmail", "dhl", "ups", "fedex", "binance", "coinbase",
    "metamask", "bank", "banque",
]
# Hebergeurs gratuits / plateformes ou n'importe qui cree un sous-domaine en
# une minute : tres utilises par le phishing (voir data/url_dataset.csv.gz).
FREE_HOSTING = (
    "000webhostapp.com", "weebly.com", "weeblysite.com", "webflow.io", "vercel.app", "netlify.app",
    "pages.dev", "workers.dev", "r2.dev", "github.io", "gitbook.io", "glitch.me", "web.app",
    "firebaseapp.com", "appspot.com", "duckdns.org", "repl.co", "godaddysites.com", "square.site",
    "blogspot.com", "wixsite.com", "dweb.link", "ipfs.io", "surge.sh", "herokuapp.com", "onrender.com",
    "my.id", "framer.app", "carrd.co", "sites.google.com", "myshopify.com", "wordpress.com",
)
LURE_WORDS = [
    "login", "signin", "verify", "verif", "secure", "update", "account", "compte", "confirm",
    "wallet", "support", "service", "auth", "recover", "unlock", "bonus", "gift", "promo",
]


def _entropy(s):
    if not s:
        return 0.0
    counts = {c: s.count(c) for c in set(s)}
    return -sum(n / len(s) * math.log2(n / len(s)) for n in counts.values())


def normalize_domain(domain):
    d = domain.strip().lower()
    d = re.sub(r"^[a-z]+://", "", d).split("/")[0].split(":")[0]
    return d[4:] if d.startswith("www.") else d


def structural_features(domain):
    d = normalize_domain(domain)
    labels = d.split(".")
    tld = labels[-1] if labels else ""
    main = labels[-2] if len(labels) >= 2 else d
    brands_in = [b for b in BRAND_WORDS if b in d]
    return [
        len(d) / 50.0,
        len(labels) / 5.0,
        sum(c.isdigit() for c in d) / max(len(d), 1),
        d.count("-") / 5.0,
        _entropy(main) / 5.0,
        1.0 if tld in RISKY_TLDS else 0.0,
        1.0 if d.startswith("xn--") or ".xn--" in d else 0.0,
        1.0 if re.fullmatch(r"[\d.]+", d) else 0.0,
        1.0 if brands_in and not any(main == b for b in brands_in) else 0.0,
        sum(w in d for w in LURE_WORDS) / 3.0,
        1.0 if len(labels) >= 4 else 0.0,
        1.0 if any(d.endswith("." + h) for h in FREE_HOSTING) else 0.0,
        max((len(x) for x in labels), default=0) / 30.0,
        len(re.findall(r"\d+", d)) / 3.0,
        sum(c in "aeiou" for c in main) / max(len(main), 1),
        1.0 if re.search(r"(.)\1\1", d) else 0.0,
    ]


class UrlModel:
    def __init__(self, vectorizer, classifier):
        self.vectorizer = vectorizer
        self.classifier = classifier

    def _X(self, domains):
        domains = [normalize_domain(d) for d in domains]
        chars = self.vectorizer.transform(domains)
        struct = csr_matrix(np.array([structural_features(d) for d in domains]))
        return hstack([chars, struct]).tocsr()

    def predict_proba(self, domains):
        return self.classifier.predict_proba(self._X(domains))[:, 1]

    def score(self, domain):
        return float(self.predict_proba([domain])[0])


_MODEL = None


def load_url_model():
    global _MODEL
    if _MODEL is None and os.path.exists(URL_MODEL_PATH):
        with open(URL_MODEL_PATH, "rb") as f:
            _MODEL = pickle.load(f)
    return _MODEL

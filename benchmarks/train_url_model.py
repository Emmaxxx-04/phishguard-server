"""Entraine url_model.pkl (modele de domaine, voir url_model.py).

Donnees :
- data/url_dataset.csv.gz (benchmarks/build_url_dataset.py), split "train" ;
- benchmarks/url_benchmark.csv (jeu v2), split "train" uniquement.
Les seuils du modele sont choisis sur le split "valid" (jamais sur le test) :
- seuil fort  = 0,3 % de fausses alertes sur les domaines legitimes de valid ;
- seuil faible = 2 % de fausses alertes.
Le split "test" et le split "external" sont mesures par benchmarks/evaluate.py.

Usage : python benchmarks/train_url_model.py
"""
import csv
import gzip
import os
import pickle
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from sklearn.feature_extraction.text import TfidfVectorizer  # noqa: E402
from sklearn.linear_model import LogisticRegression  # noqa: E402
from sklearn.metrics import roc_auc_score  # noqa: E402

from url_model import UrlModel, URL_MODEL_PATH, normalize_domain  # noqa: E402

with gzip.open(os.path.join(ROOT, "data", "url_dataset.csv.gz"), "rt", encoding="utf-8") as f:
    rows = list(csv.DictReader(f))
v2 = list(csv.DictReader(open(os.path.join(ROOT, "benchmarks", "url_benchmark.csv"))))

train = [r for r in rows if r["split"] == "train"] + [r for r in v2 if r["split"] == "train"]
valid = [r for r in rows if r["split"] == "valid"]
print(f"Entrainement : {len(train)} domaines ({sum(int(r['label']) for r in train)} phishing)")

vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), min_df=3, sublinear_tf=True, max_features=200000)
vec.fit([normalize_domain(r["domain"]) for r in train])
model = UrlModel(vec, LogisticRegression(max_iter=3000, C=2.0))
model.classifier.fit(model._X([r["domain"] for r in train]), [int(r["label"]) for r in train])

p = model.predict_proba([r["domain"] for r in valid])
y = np.array([int(r["label"]) for r in valid])
neg, pos = p[y == 0], p[y == 1]
model.strong_threshold = round(float(np.quantile(neg, 1 - 0.003)), 3)
model.weak_threshold = round(float(np.quantile(neg, 1 - 0.02)), 3)
print(f"AUC (valid) = {roc_auc_score(y, p):.3f}")
for name, t in (("fort", model.strong_threshold), ("faible", model.weak_threshold)):
    print(f"seuil {name} {t:.3f} : rappel={np.mean(pos >= t):.1%}  faux_positifs={np.mean(neg >= t):.1%}")

with open(URL_MODEL_PATH, "wb") as f:
    pickle.dump(model, f)
print("url_model.pkl sauvegarde", os.path.getsize(URL_MODEL_PATH) // 1024, "Ko")

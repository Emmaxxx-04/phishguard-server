"""Entraine url_model.pkl sur benchmarks/url_benchmark.csv (split train) et
l'evalue sur le split test. Usage : python benchmarks/train_url_model.py"""
import csv
import os
import pickle
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score

from url_model import UrlModel, URL_MODEL_PATH, normalize_domain

rows = list(csv.DictReader(open(os.path.join(ROOT, "benchmarks", "url_benchmark.csv"))))
train = [r for r in rows if r["split"] == "train"]
test = [r for r in rows if r["split"] == "test"]

vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=3, sublinear_tf=True, max_features=60000)
vec.fit([normalize_domain(r["domain"]) for r in train])
model = UrlModel(vec, LogisticRegression(max_iter=3000, C=2.0))
Xtr = model._X([r["domain"] for r in train])
model.classifier.fit(Xtr, [int(r["label"]) for r in train])

p = model.predict_proba([r["domain"] for r in test])
y = [int(r["label"]) for r in test]
print(f"AUC test = {roc_auc_score(y, p):.3f}")
for t in (0.5, 0.6, 0.7, 0.8, 0.9):
    tp = sum(1 for yi, pi in zip(y, p) if yi and pi >= t)
    fp = sum(1 for yi, pi in zip(y, p) if not yi and pi >= t)
    pos = sum(y); neg = len(y) - pos
    print(f"seuil {t:.1f}: rappel={tp/pos:.1%}  faux_positifs={fp/neg:.1%}")

with open(URL_MODEL_PATH, "wb") as f:
    pickle.dump(model, f)
print("url_model.pkl sauvegarde", os.path.getsize(URL_MODEL_PATH) // 1024, "Ko")

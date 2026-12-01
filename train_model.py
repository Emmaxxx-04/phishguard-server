"""
Entraine le classifieur de messages et le sauvegarde dans model.pkl.

Modele : Regression Logistique sur deux familles de TF-IDF :
- mots et paires de mots (« code secret », « par erreur ») : explicables,
  ce sont eux qu'affiche l'interface ;
- morceaux de 2 a 5 caracteres : robustes aux fautes, au langage SMS
  (« tranfere », « renvoi moi ») et aux variantes francais/anglais.

Donnees : data/messages_benchmark.csv (voir benchmarks/build_messages_dataset.py),
split "train" uniquement. Le split "test" sert a mesurer la qualite
(benchmarks/evaluate.py) et n'est jamais vu a l'entrainement.
Les SMS anglais UCI (tres nombreux) recoivent un poids de 0,3 pour ne pas
ecraser les messages francophones d'Afrique de l'Ouest.
Le parametre C est choisi par validation croisee sur le train uniquement.

Usage: python3 train_model.py
"""
import pickle

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import FeatureUnion

UCI_WEIGHT = 0.3

df = pd.read_csv("data/messages_benchmark.csv")
train = df[df["split"] == "train"].reset_index(drop=True)
weights = np.where(train["source"] == "uci-sms-spam", UCI_WEIGHT, 1.0)


def build(C):
    vectorizer = FeatureUnion([
        ("w", TfidfVectorizer(lowercase=True, strip_accents="unicode", ngram_range=(1, 2), sublinear_tf=True)),
        ("c", TfidfVectorizer(lowercase=True, strip_accents="unicode", analyzer="char_wb",
                              ngram_range=(2, 5), min_df=2, sublinear_tf=True)),
    ])
    return vectorizer, LogisticRegression(max_iter=3000, C=C, class_weight="balanced")


def fit(texts, labels, w, C):
    vec, clf = build(C)
    clf.fit(vec.fit_transform(texts), labels, sample_weight=w)
    return vec, clf


# Choix de C par validation croisee (5 plis), F1 mesure sur les messages
# francophones / africains (hors UCI), le cas d'usage principal.
best = None
for C in (1.0, 2.0, 4.0, 8.0, 16.0):
    scores = []
    for tr_idx, va_idx in StratifiedKFold(5, shuffle=True, random_state=42).split(train["text"], train["label"]):
        vec, clf = fit(train["text"][tr_idx], train["label"][tr_idx], weights[tr_idx], C)
        va = train.iloc[va_idx]
        va = va[va["source"] != "uci-sms-spam"]
        scores.append(f1_score(va["label"], clf.predict(vec.transform(va["text"]))))
    print(f"C={C:<4} F1 validation croisee (hors UCI) = {np.mean(scores):.3f} ± {np.std(scores):.3f}")
    if best is None or np.mean(scores) > best[1]:
        best = (C, np.mean(scores))

vec, clf = fit(train["text"], train["label"], weights, best[0])
with open("model.pkl", "wb") as f:
    pickle.dump({"model": clf, "vectorizer": vec}, f)
print(f"Modele sauvegarde dans model.pkl (C={best[0]}, {len(train)} messages d'entrainement)")

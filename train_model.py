"""
Entraine le classifieur de messages (TF-IDF + Regression Logistique) et le
sauvegarde dans model.pkl.

Donnees : data/messages_benchmark.csv (voir benchmarks/build_messages_dataset.py),
split "train" uniquement. Le split "test" sert a mesurer la qualite
(benchmarks/evaluate.py) et n'est jamais vu a l'entrainement.

Usage: python3 train_model.py
"""
import pickle

import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report
from sklearn.model_selection import StratifiedKFold, cross_val_score
from sklearn.pipeline import make_pipeline

df = pd.read_csv("data/messages_benchmark.csv")
train = df[df["split"] == "train"]
test = df[df["split"] == "test"]


def build():
    vectorizer = TfidfVectorizer(
        lowercase=True, strip_accents="unicode", ngram_range=(1, 2), min_df=1, sublinear_tf=True,
    )
    model = LogisticRegression(max_iter=2000, C=4.0, class_weight="balanced")
    return vectorizer, model


vec, clf = build()
cv = cross_val_score(make_pipeline(*build()), df["text"], df["label"], scoring="f1",
                     cv=StratifiedKFold(5, shuffle=True, random_state=42))
print(f"F1 en validation croisee (5 plis, modele ML seul) : {cv.mean():.3f} ± {cv.std():.3f}")

X_train = vec.fit_transform(train["text"])
clf.fit(X_train, train["label"])
print("=== Modele ML seul, jeu de test ===")
print(classification_report(test["label"], clf.predict(vec.transform(test["text"])), zero_division=0))

with open("model.pkl", "wb") as f:
    pickle.dump({"model": clf, "vectorizer": vec}, f)
print(f"Modele sauvegarde dans model.pkl ({len(train)} messages d'entrainement)")

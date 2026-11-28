"""
Assemble data/messages_benchmark.csv : messages d'arnaque et messages
legitimes, en francais et en anglais, avec un decoupage train/test fixe.

Sources :
- data/dataset.csv : exemples FishGuard (contexte Togo), redigés par l'equipe.
- Stop Arnaque 237 (Cameroun), licence CC BY 4.0 :
  "Stop Arnaque 237: Cameroon Scam Reports Dataset.
   https://github.com/kadian-arch/stop-arnaque-237"
  Vrais messages d'arnaque signales + vrais messages legitimes d'operateurs
  (MTN, Orange, banques...), anonymises. On garde le decoupage train/test
  propose par les auteurs (aucun doublon de formulation entre les deux).

Usage : python benchmarks/build_messages_dataset.py CHEMIN/stop-arnaque-237/data/messages.csv
"""
import csv
import hashlib
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
out_rows = []

with open(os.path.join(ROOT, "data", "dataset.csv"), encoding="utf-8") as f:
    for r in csv.DictReader(f):
        h = int(hashlib.sha1(r["text"].encode()).hexdigest(), 16)
        out_rows.append({
            "text": r["text"].strip(), "label": int(r["label"]), "language": "fr",
            "source": "fishguard", "split": "test" if h % 5 == 0 else "train",
        })

with open(sys.argv[1], encoding="utf-8") as f:
    for r in csv.DictReader(f):
        if r["text_type"] != "verbatim" or r["multi_scam"] == "True":
            continue
        lang = r["language"] if r["language"] in ("fr", "en") else "autre"
        out_rows.append({
            "text": r["text"].strip(), "label": 1 if r["label"] == "scam" else 0, "language": lang,
            "source": "stop-arnaque-237", "split": r["split"],
        })

with open(os.path.join(ROOT, "data", "messages_benchmark.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=["text", "label", "language", "source", "split"])
    w.writeheader()
    w.writerows(out_rows)

for split in ("train", "test"):
    rows = [r for r in out_rows if r["split"] == split]
    print(split, len(rows), "dont arnaques:", sum(r["label"] for r in rows))

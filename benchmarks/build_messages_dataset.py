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

- data/togo_messages.csv : 134 messages redigés par FishGuard a partir de
  schemas d'arnaques connus au Togo (faux transfert Flooz/TMoney, faux agent,
  faux Novissi, fausse coupure CEET, faux recrutement...) et de vrais formats
  de messages legitimes (recus de transfert, codes OTP, promos operateurs,
  tontine, ecole). Son split "test" (49 messages) n'est jamais vu a
  l'entrainement.
- SMS Spam Collection (Almeida & Gomez Hidalgo, UCI), licence CC BY 4.0 :
  5 574 SMS anglais reels (747 spams : faux gains, numeros surtaxes...).
  Optionnel (2e argument). Decoupage 80/20 fixe par empreinte du texte.

Usage : python benchmarks/build_messages_dataset.py CHEMIN/stop-arnaque-237/data/messages.csv [CHEMIN/sms.tsv]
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

with open(os.path.join(ROOT, "data", "togo_messages.csv"), encoding="utf-8") as f:
    for r in csv.DictReader(f):
        out_rows.append({
            "text": r["text"].strip(), "label": int(r["label"]), "language": "fr",
            "source": "fishguard-togo", "split": r["split"],
        })
for r in out_rows:
    if r["source"] == "fishguard-togo" and r["text"].startswith(("Your ", "Hi,", "Hello", "Dear", "Free ", "Congratulations")):
        r["language"] = "en"

if len(sys.argv) > 2:
    with open(sys.argv[2], encoding="utf-8") as f:
        for line in f:
            lab, text = line.rstrip("\n").split("\t", 1)
            h = int(hashlib.sha1(text.encode()).hexdigest(), 16)
            out_rows.append({
                "text": text.strip(), "label": 1 if lab == "spam" else 0, "language": "en",
                "source": "uci-sms-spam", "split": "test" if h % 5 == 0 else "train",
            })

# Un meme texte ne doit jamais etre a la fois en train et en test.
test_texts = {r["text"].lower() for r in out_rows if r["split"] == "test"}
out_rows = [r for r in out_rows if r["split"] == "test" or r["text"].lower() not in test_texts]
seen = set()
out_rows = [r for r in out_rows if not ((r["text"].lower(), r["split"]) in seen or seen.add((r["text"].lower(), r["split"])))]

with open(os.path.join(ROOT, "data", "messages_benchmark.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=["text", "label", "language", "source", "split"])
    w.writeheader()
    w.writerows(out_rows)

for split in ("train", "test"):
    rows = [r for r in out_rows if r["split"] == split]
    print(split, len(rows), "dont arnaques:", sum(r["label"] for r in rows))

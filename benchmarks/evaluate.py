"""
Mesure la qualite de detection de FishGuard sur des jeux de test publics.

  python benchmarks/evaluate.py urls      # domaines phishing vs legitimes (v2 et v3)
  python benchmarks/evaluate.py messages  # SMS / messages arnaque vs legitimes

"Detecte" = classe SUSPECT ou PHISHING. On rapporte :
- rappel (taux de detection) : part des menaces reellement signalees ;
- precision : part des alertes qui sont de vraies menaces ;
- faux positifs : part des elements legitimes signales a tort.
"""
import csv
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


def report(name, y_true, y_pred):
    tp = sum(1 for t, p in zip(y_true, y_pred) if t and p)
    fp = sum(1 for t, p in zip(y_true, y_pred) if not t and p)
    fn = sum(1 for t, p in zip(y_true, y_pred) if t and not p)
    tn = sum(1 for t, p in zip(y_true, y_pred) if not t and not p)
    recall = tp / (tp + fn) if tp + fn else 0
    precision = tp / (tp + fp) if tp + fp else 0
    fpr = fp / (fp + tn) if fp + tn else 0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0
    print(f"{name}: n={len(y_true)}  rappel={recall:.1%}  precision={precision:.1%}  "
          f"faux_positifs={fpr:.1%}  F1={f1:.3f}")
    return {"recall": recall, "precision": precision, "fpr": fpr, "f1": f1, "n": len(y_true)}


def _eval_domains(name, rows):
    from analyzer import PhishingAnalyzer
    a = PhishingAnalyzer()
    y = [int(r["label"]) for r in rows]
    pred = [a.analyze(f"https://{r['domain']}/", channel="url-check", url_only=True)["label"] != "LEGITIME" for r in rows]
    return report(name, y, pred)


def eval_urls(split="test"):
    """Jeu v2 (novembre 2026, 2 920 domaines) : garde pour comparer avant/apres."""
    rows = [r for r in csv.DictReader(open(os.path.join(ROOT, "benchmarks", "url_benchmark.csv"))) if r["split"] == split]
    return _eval_domains("URL v2 (domaines)", rows)


def eval_urls_v3():
    """Jeu v3 (data/url_dataset.csv.gz) : test (~20 000 domaines) et test
    externe (5 000 domaines de phishing d'une AUTRE source, Blocklist Project)."""
    import gzip
    with gzip.open(os.path.join(ROOT, "data", "url_dataset.csv.gz"), "rt", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    out = {"test": _eval_domains("URL v3 test", [r for r in rows if r["split"] == "test"])}
    out["external"] = _eval_domains("URL v3 source externe (phishing seul)",
                                    [r for r in rows if r["split"] == "external"])
    return out


def eval_westafrica():
    """Banc ouest-africain (benchmarks/westafrica_domains.csv) : taux de
    detection par type d'imitation, et fausses alertes sur les sites
    legitimes de la region et les labos de formation."""
    from analyzer import PhishingAnalyzer
    a = PhishingAnalyzer()
    rows = list(csv.DictReader(open(os.path.join(ROOT, "benchmarks", "westafrica_domains.csv"))))
    out = {}
    for cat in dict.fromkeys(r["category"] for r in rows):
        sub = [r for r in rows if r["category"] == cat]
        flagged = [a.analyze(f"https://{r['domain']}/", channel="url-check", url_only=True)["label"] != "LEGITIME"
                   for r in sub]
        rate = sum(flagged) / len(sub)
        what = "detectes" if sub[0]["label"] == "1" else "signales a tort"
        print(f"Ouest-Afrique {cat:24s} n={len(sub):4d}  {what}={rate:.1%}")
        out[cat] = rate
    return out


def eval_url_tail(phish_ratio_note=True):
    """Faux positifs sur des domaines legitimes PEU CONNUS (rangs 300 000 a
    1 000 000), jamais vus a l'entrainement : plus proche de la realite que
    le top des sites. Necessite TOP1M_CSV (chemin du fichier top-1m.csv)."""
    import random
    from analyzer import PhishingAnalyzer
    path = os.environ.get("TOP1M_CSV")
    if not path:
        return None
    a = PhishingAnalyzer()
    random.seed(7)
    tail = [row[1] for row in csv.reader(open(path))][300000:]
    sample = random.sample(tail, 3000)
    flagged = [a.analyze(f"https://{d}/", channel="url-check", url_only=True)["label"] != "LEGITIME" for d in sample]
    rate = sum(flagged) / len(flagged)
    print(f"URL legitimes peu connus: n={len(sample)}  faux_positifs={rate:.1%}")
    return rate


def eval_messages(split="test"):
    from analyzer import PhishingAnalyzer
    a = PhishingAnalyzer()
    rows = [r for r in csv.DictReader(open(os.path.join(ROOT, "data", "messages_benchmark.csv"), encoding="utf-8")) if r["split"] == split]
    y = [int(r["label"]) for r in rows]
    pred = [a.analyze(r["text"], channel="sms")["label"] != "LEGITIME" for r in rows]
    out = report("Messages (tout le test)", y, pred)
    groups = {
        "v2 : FishGuard + Stop Arnaque 237 (Cameroun, reels)": ("fishguard", "stop-arnaque-237"),
        "scenarios togolais (rediges, indicatif)": ("fishguard-togo",),
        "SMS anglais UCI (reels)": ("uci-sms-spam",),
    }
    for name, sources in groups.items():
        idx = [i for i, r in enumerate(rows) if r["source"] in sources]
        if idx:
            out[name] = report(f"  {name}", [y[i] for i in idx], [pred[i] for i in idx])
    for lang in sorted({r["language"] for r in rows}):
        idx = [i for i, r in enumerate(rows) if r["language"] == lang]
        if len(idx) >= 10:
            report(f"  langue={lang}", [y[i] for i in idx], [pred[i] for i in idx])
    return out


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "all"
    if what in ("urls", "all"):
        eval_urls()
        eval_urls_v3()
        eval_url_tail()
    if what in ("urls", "westafrica", "all"):
        eval_westafrica()
    if what in ("messages", "all"):
        eval_messages()

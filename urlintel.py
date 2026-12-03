"""
Module de forensic URL/domaine pour la detection de phishing.
Techniques: typosquatting (distance d'edition), homographes/punycode,
TLD suspects, IP litterale, raccourcisseurs d'URL, sous-domaines excessifs.
"""
import re
import math
from urllib.parse import urlparse

from url_model import load_url_model

# Seuils par defaut du modele de domaine. Le modele entraine porte ses propres
# seuils (strong_threshold / weak_threshold), choisis sur un jeu de validation
# pour viser 0,3 % et 2 % de fausses alertes (benchmarks/train_url_model.py).
URL_MODEL_STRONG = 0.90
URL_MODEL_WEAK = 0.75

# Marques legitimes cibles frequentes de phishing au Togo / en Afrique de l'Ouest
KNOWN_BRANDS = {
    "tmoney": ["tmoney.tg"],
    "flooz": ["moov-africa.tg", "flooz.tg"],
    "ecobank": ["ecobank.com"],
    "uba": ["ubagroup.com", "uba.tg"],
    "orabank": ["orabank.net"],
    "togocom": ["togocom.tg"],
    "moov": ["moov-africa.tg"],
    "brvm": ["brvm.org"],
    "whatsapp": ["whatsapp.com"],
    "gmail": ["gmail.com", "google.com"],
    "microsoft": ["microsoft.com", "office.com", "live.com"],
    "paypal": ["paypal.com"],
    "otr": ["otr.tg"],
    "dhl": ["dhl.com"],
    "ems": ["emstogo.tg", "ems.com"],
    "apple": ["apple.com", "icloud.com"],
    "netflix": ["netflix.com"],
    "facebook": ["facebook.com"],
    "instagram": ["instagram.com"],
    "amazon": ["amazon.com", "amazonaws.com", "amazon.fr"],
}

SUSPICIOUS_TLDS = [".tk", ".ml", ".ga", ".cf", ".gq", ".xyz", ".top", ".info",
                    ".click", ".link", ".work", ".loan", ".win", ".buzz", ".cyou",
                    ".surf", ".rest", ".cfd", ".sbs", ".icu", ".mom"]

URL_SHORTENERS = ["bit.ly", "tinyurl.com", "t.co", "goo.gl", "is.gd", "ow.ly",
                   "buff.ly", "cutt.ly", "shorturl.at"]

URL_REGEX = re.compile(r"https?://[^\s<>\"']+", re.IGNORECASE)
BARE_DOMAIN_REGEX = re.compile(
    r"\b(?:[a-z0-9-]+\.)+(?:tk|ml|ga|cf|gq|xyz|top|info|click|link|work|loan|win|"
    r"com|net|org|tg|ly|co|io|app|site)\b(?:/[^\s<>\"']*)?",
    re.IGNORECASE,
)


def levenshtein(a: str, b: str) -> int:
    """Distance d'edition classique (DP), sans dependance externe."""
    if a == b:
        return 0
    la, lb = len(a), len(b)
    if la == 0:
        return lb
    if lb == 0:
        return la
    prev = list(range(lb + 1))
    for i in range(1, la + 1):
        curr = [i] + [0] * lb
        for j in range(1, lb + 1):
            cost = 0 if a[i - 1] == b[j - 1] else 1
            curr[j] = min(prev[j] + 1, curr[j - 1] + 1, prev[j - 1] + cost)
        prev = curr
    return prev[lb]


def extract_urls(text: str):
    with_protocol = URL_REGEX.findall(text)
    covered_spans = set()
    for u in with_protocol:
        covered_spans.add(u)

    bare = BARE_DOMAIN_REGEX.findall(text)
    # findall avec groupes retourne parfois des tuples ; on reconstruit via finditer pour le texte complet
    bare_matches = [m.group(0) for m in BARE_DOMAIN_REGEX.finditer(text)]

    results = list(with_protocol)
    for b in bare_matches:
        # ignore si deja capture comme partie d'une URL avec protocole
        if any(b in u for u in with_protocol):
            continue
        results.append("http://" + b)  # normalise pour le parsing en aval
    return results


def extract_domain(url: str) -> str:
    try:
        parsed = urlparse(url)
        return parsed.netloc.lower().split(":")[0]
    except Exception:
        return ""


def is_ip_literal(domain: str) -> bool:
    return bool(re.match(r"^\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}$", domain))


def is_punycode(domain: str) -> bool:
    return "xn--" in domain


# Suffixes publics a deux niveaux les plus courants (co.uk, com.ng, gouv.tg...)
MULTI_PART_SUFFIXES = {
    "co.uk", "org.uk", "ac.uk", "gov.uk", "com.au", "net.au", "co.za", "co.jp", "ne.jp",
    "com.br", "com.cn", "net.cn", "gov.cn", "com.ng", "gov.ng", "com.gh", "co.ke", "co.in",
    "com.tr", "com.mx", "co.id", "com.tg", "gouv.tg", "gouv.ci", "gouv.sn", "gouv.bj",
    "gouv.fr", "gov.tg", "com.sn", "com.ci", "co.ci", "com.bj",
}


def registrable_domain(domain: str) -> str:
    """'mail.ecobank.com' -> 'ecobank.com' ; 'x.y.co.uk' -> 'y.co.uk'."""
    labels = domain.lower().strip(".").split(".")
    if len(labels) >= 3 and ".".join(labels[-2:]) in MULTI_PART_SUFFIXES:
        return ".".join(labels[-3:])
    return ".".join(labels[-2:])


def subdomain_depth(domain: str) -> int:
    d = domain.lower().replace("www.", "", 1) if domain.lower().startswith("www.") else domain.lower()
    return max(d.count(".") - registrable_domain(d).count("."), 0)


def _is_official(domain_clean, official_domains):
    return any(domain_clean == o or domain_clean.endswith("." + o) for o in official_domains)


def check_typosquatting(domain: str):
    """Compare le domaine aux marques connues. Retourne (marque_ciblee, distance) si suspect.

    On compare le nom PRINCIPAL du domaine (ecobank dans mail.ecobank.com), pas
    le premier sous-domaine : sinon "mail" ressemblait a "gmail" et "app" a
    "apple". Les marques courtes (uba, ems, dhl...) ne sont reconnues que comme
    mot entier, pour ne pas les trouver dans "rubart" ou "hazemsakeek"."""
    domain_clean = domain.lower().replace("www.", "")
    reg = registrable_domain(domain_clean)
    base = reg.split(".")[0]
    tokens = set(re.split(r"[^a-z]+", domain_clean))

    for brand, official_domains in KNOWN_BRANDS.items():
        if _is_official(domain_clean, official_domains):
            continue  # domaine officiel ou l'un de ses sous-domaines
        dist = levenshtein(base, brand)
        max_dist = 1 if len(brand) <= 6 else 2
        if len(brand) >= 5 and len(base) >= 4 and 0 < dist <= max_dist:
            return brand, dist
        contained = brand in tokens if len(brand) <= 4 else brand in domain_clean
        if contained:
            return brand, 0
    return None, None


# Liste blanche de securite : grandes plateformes mondiales + institutions locales,
# jamais soumises a la detection generique "domaine aleatoire" pour eviter tout faux positif.
ALLOWLIST_DOMAINS = {
    "google.com", "gmail.com", "youtube.com", "facebook.com", "whatsapp.com",
    "instagram.com", "twitter.com", "x.com", "linkedin.com", "microsoft.com",
    "office.com", "live.com", "amazon.com", "github.com", "wikipedia.org",
    "apple.com", "paypal.com", "netflix.com", "spotify.com", "tiktok.com",
    "togocom.tg", "ecobank.com", "ubagroup.com", "uba.tg", "tmoney.tg",
    "flooz.tg", "moov-africa.tg", "brvm.org", "orabank.net", "yahoo.com",
    "outlook.com", "chatgpt.com", "openai.com", "anthropic.com", "claude.ai",
    # Plateformes de formation en cybersecurite : leurs labos envoient des
    # liens aux noms generes (ex: 192-168-2-2--14002--...fra.labs.training.
    # fortinet.com) qui ressemblent a du phishing mais n'en sont pas.
    "fortinet.com", "hackviser.com",
}


def is_allowlisted_domain(domain: str) -> bool:
    d = domain.replace("www.", "")
    return any(d == allowed or d.endswith("." + allowed) for allowed in ALLOWLIST_DOMAINS)


def looks_randomly_generated(label: str) -> bool:
    """Heuristique conservatrice : les vrais mots/marques ont des voyelles et peu
    de chiffres. Une chaine sans voyelle ou tres riche en chiffres ressemble
    davantage a un identifiant genere automatiquement qu'a un nom de domaine reel."""
    if len(label) < 6:
        return False  # trop court pour juger de maniere fiable, on evite le faux positif
    vowels = set("aeiou")
    vowel_count = sum(1 for c in label if c in vowels)
    digit_count = sum(1 for c in label if c.isdigit())
    vowel_ratio = vowel_count / len(label)
    digit_ratio = digit_count / len(label)

    if vowel_ratio < 0.15:
        return True
    if digit_ratio > 0.3 and vowel_ratio < 0.25:
        return True
    return False


def analyze_urls(text: str):
    """Analyse toutes les URLs d'un texte. Retourne (score_ajout, reasons, domains_extraits)."""
    urls = extract_urls(text)
    if not urls:
        return 0.0, [], []

    score = 0.0
    reasons = []
    domains = []

    for url in urls:
        domain = extract_domain(url)
        if not domain:
            continue
        domains.append(domain)

        if is_ip_literal(domain):
            score += 0.30
            reasons.append(f"Lien pointant vers une adresse IP brute ({domain}) au lieu d'un nom de domaine")

        if is_punycode(domain):
            score += 0.30
            reasons.append(f"Domaine encode en punycode (technique d'homographe): {domain}")

        for shortener in URL_SHORTENERS:
            d = domain.replace("www.", "")
            if d == shortener or d.endswith("." + shortener):
                score += 0.15
                reasons.append(f"Raccourcisseur d'URL detecte ({shortener}) — destination masquee")
                break

        for tld in SUSPICIOUS_TLDS:
            if domain.endswith(tld):
                score += 0.15
                reasons.append(f"Extension de domaine a risque ({tld}): {domain}")
                break

        if not is_ip_literal(domain) and subdomain_depth(domain) >= 3:
            score += 0.10
            reasons.append(f"Nombre inhabituel de sous-domaines ({domain})")

        brand, dist = check_typosquatting(domain)
        if brand:
            if dist == 0:
                score += 0.35
                reasons.append(f"Imite le nom de la marque '{brand}' dans un domaine non-officiel: {domain}")
            else:
                score += 0.30
                reasons.append(f"Typosquatting probable de '{brand}' (distance d'edition {dist}): {domain}")

        # Modele appris sur ~82 000 domaines reels (voir url_model.py et
        # benchmarks/) : capte les motifs de domaines de phishing que les
        # regles ci-dessus ne connaissent pas. Volontairement prudent : seul
        # un score tres eleve suffit a lui seul a rendre un lien SUSPECT.
        if not is_allowlisted_domain(domain) and not is_ip_literal(domain):
            model = load_url_model()
            if model is not None:
                p = model.score(domain)
                strong = getattr(model, "strong_threshold", URL_MODEL_STRONG)
                weak = getattr(model, "weak_threshold", URL_MODEL_WEAK)
                if p >= strong:
                    score += 0.35
                    reasons.append(f"Le modele FishGuard reconnait un domaine typique du phishing ({p:.0%}): {domain}")
                elif p >= weak:
                    score += 0.15
                    reasons.append(f"Domaine ressemblant a des domaines de phishing connus ({p:.0%}): {domain}")

        # Detection generique de domaines a l'aspect genere aleatoirement,
        # pour les liens qui n'imitent aucune marque connue mais restent louches.
        if not is_allowlisted_domain(domain) and not is_ip_literal(domain):
            label = domain.replace("www.", "").split(".")[0]
            if looks_randomly_generated(label):
                score += 0.20
                reasons.append(f"Nom de domaine a l'aspect genere aleatoirement ({label}) — signe frequent de site jetable/malveillant")

    return min(score, 1.0), reasons, domains

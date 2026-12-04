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
    # Ajouts decembre 2026 : marques et services les plus imites au Togo et
    # dans la region (voir benchmarks/westafrica_domains.csv).
    "yas": ["yas.tg", "togocom.tg"],
    "mixx": ["yas.tg", "togocom.tg", "mixx.tg"],
    "mtn": ["mtn.com", "mtnonline.com"],
    "momo": ["mtn.com", "momo.africa"],
    "orangemoney": ["orange.com"],
    "orange": ["orange.com", "orange.fr"],
    "wave": ["wave.com"],
    "cnss": ["cnss.tg"],
    "ceet": ["ceet.tg"],
    "tde": ["tde.tg"],
    "novissi": ["novissi.gouv.tg"],
    "bceao": ["bceao.int"],
    "republiquetogolaise": ["republiquetogolaise.com"],
    "jumia": ["jumia.com", "jumia.com.ng", "jumia.ci", "jumia.sn"],
    "gozem": ["gozem.co"],
    "moovafrica": ["moov-africa.tg"],
    "ubagroup": ["ubagroup.com", "uba.tg"],
}

# Marques presentes dans plusieurs pays avec le meme nom : orange.ci,
# mtn.cm, moov-africa.bj, mtn.com.gh... sont officiels.
REGIONAL_CCTLDS = (
    "tg|bj|ci|sn|ml|bf|ne|cm|gh|ng|gn|cg|cd|ga|td|mr|gm|sl|lr|rw|ug|ke|za|fr|be|ch|ca"
)
REGIONAL_OFFICIAL = re.compile(
    r"(^|\.)(orange|mtn|moov-africa|wave|jumia|uba|ubagroup|ecobank|orabank|coris-bank|nsia|"
    r"sunu|orangemoney|cie|senelec)\.(com\.|co\.)?(" + REGIONAL_CCTLDS + r")$"
)

# Mots que les escrocs collent au nom d'une marque : "tmoney-bonus",
# "ceettg", "mtn-momo-promo", "cnssmoney".
LURE_AFFIXES = {
    "tg", "togo", "ci", "sn", "bj", "cm", "ml", "bf", "ne", "gh", "ng", "africa", "afrique",
    "promo", "bonus", "gain", "gains", "cadeau", "gift", "free", "gratuit", "secure", "securite",
    "verif", "verify", "verification", "valid", "validation", "service", "services", "client",
    "clients", "support", "aide", "help", "money", "momo", "cash", "pay", "paiement", "payment",
    "login", "signin", "compte", "account", "inscription", "recrutement", "online", "web", "app",
    "update", "maj", "info", "infos", "officiel", "official", "net", "pro", "plus", "transfert",
}

# Sous-domaines generes par des machines (labos de formation, CDN, cloud) :
# identifiants hexadecimaux, adresses IP ecrites avec des tirets.
TECHNICAL_LABEL = re.compile(
    r"([0-9a-f]{16,}|(exploit|lab|labs|instance|vm|box|node|env)-[0-9a-f]{12,}|"
    r"\d{1,3}(-\d{1,3}){3}(--[a-z0-9-]+)?|"
    # Sous-domaines de suivi des plateformes d'envoi (SendGrid et autres) :
    # url1234.render.com, em5678.exemple.com.
    r"(url|em)\d{1,6})"
)

GOV_TOKENS = {"gouv", "gov", "gouvernement", "government", "govt", "ministere", "ministry", "minister"}
GOV_SUFFIX = re.compile(r"(^|\.)((gouv|gov|govt)\.[a-z]{2}(\.[a-z]{2})?|gov|gouv\.fr|gov\.uk)$")
# Pays ou l'on cherche les fautes de frappe sur les extensions et les noms
# courts (Afrique de l'Ouest et centrale) ; pas .fr ou .ca, ou "mtv.fr" et
# "ubc.ca" sont de vrais sites.
TYPO_CCTLDS = {"tg", "bj", "ci", "sn", "ml", "bf", "ne", "cm", "gh", "ng", "gn", "cg", "cd", "ga", "td"}
# Marques qui sont aussi des mots courants : traitees comme les noms courts
# (il faut un mot d'appat a cote : "orange-money-ci", pas "orange-business").
COMMON_WORD_BRANDS = {"orange"}

SHORTENER_NAMES = ["bitly", "tinyurl", "cuttly", "shorturl", "rebrandly"]

LEET = str.maketrans({"0": "o", "1": "l", "3": "e", "4": "a", "5": "s", "7": "t", "@": "a"})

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


def _norm_label(label):
    """'t-m0ney' -> 'tmoney' : tirets retires, chiffres deguises en lettres."""
    return re.sub(r"[^a-z]", "", label.lower().translate(LEET))


def is_official_brand_domain(domain_clean, official_domains):
    return _is_official(domain_clean, official_domains) or bool(REGIONAL_OFFICIAL.search(domain_clean))


def _strip_affixes(token):
    """'ceettg' -> 'ceet' ; 'bonustmoney' -> 'tmoney' ; 'cnssmoney' -> 'cnss'."""
    out = {token}
    for a in LURE_AFFIXES:
        if token.startswith(a) and len(token) - len(a) >= 3:
            out.add(token[len(a):])
        if token.endswith(a) and len(token) - len(a) >= 3:
            out.add(token[:-len(a)])
    return out


def check_typosquatting(domain: str):
    """Compare le domaine aux marques connues. Retourne (marque_ciblee, distance) si suspect.

    - On compare le nom PRINCIPAL du domaine (ecobank dans mail.ecobank.com),
      pas le premier sous-domaine : sinon "mail" ressemblait a "gmail".
    - Les tirets et les chiffres deguises en lettres sont neutralises :
      "t-money-tg.com" et "t0gocom.tg" imitent tmoney et togocom.
    - Les marques courtes (uba, mtn, otr, cnss, wave...) ne sont reconnues que
      comme mot entier, collees a un mot d'appat ("cnssmoney", "otr-tg") ou
      accompagnees d'un tel mot ("mtn-momo-promo") : "wave" seul est un mot
      anglais courant, "uba" se trouve dans "rubart"."""
    domain_clean = domain.lower().replace("www.", "")
    reg = registrable_domain(domain_clean)
    reg_label = reg.split(".")[0]
    base = _norm_label(reg_label)
    raw_tokens = [t for t in re.split(r"[^a-z0-9]+", domain_clean.translate(LEET)) if t]
    tokens = set(raw_tokens)
    # Sous-domaines + nom principal, sans l'extension : "tmoney.bonus-togo.com"
    # -> "tmoneybonustogo".
    name_labels = domain_clean[: len(domain_clean) - len(reg)].split(".")[:-1] + [reg_label]
    norm_labels = [_norm_label(x) for x in name_labels]

    for brand, official_domains in KNOWN_BRANDS.items():
        if is_official_brand_domain(domain_clean, official_domains):
            continue  # domaine officiel ou l'un de ses sous-domaines
        if len(brand) >= 5 and brand not in COMMON_WORD_BRANDS:
            if any(brand in x for x in norm_labels):
                return brand, 0
            dist = levenshtein(base, brand)
            max_dist = 1 if len(brand) <= 7 else 2
            if len(base) >= 4 and 0 < dist <= max_dist and _plausible_typo(base, brand, dist, reg):
                return brand, dist
            # "tmoneyy-bonus" : on compare aussi chaque mot du nom principal
            # (pas les sous-domaines : "mail" ressemblerait a "gmail")
            for t in [x for x in re.split(r"[^a-z0-9]+", reg_label.translate(LEET)) if x]:
                for core in _strip_affixes(_norm_label(t)):
                    d2 = levenshtein(core, brand)
                    if len(core) >= 5 and 0 < d2 <= max_dist and _plausible_typo(core, brand, d2, reg):
                        return brand, d2
        else:
            if brand in tokens and any(t in LURE_AFFIXES and t != brand for t in tokens):
                return brand, 0
            if any(brand in _strip_affixes(t) and t != brand for t in tokens):
                return brand, 0
            # Faute de frappe sur un nom court officiel sous la meme extension
            # nationale : "cnsr.tg", "otr7.tg", "mtnl.cm". Pas en .com, ou
            # "waver.com" est un mot ordinaire.
            tld = reg.rsplit(".", 1)[-1]
            if base == brand and reg_label != brand and len(tld) == 2 and \
                    tld in _official_cctlds(brand, official_domains):
                return brand, 1  # "otr6.tg", "c-eet.tg"
            if len(tld) == 2 and tld in _official_cctlds(brand, official_domains) and \
                    len(base) >= 3 and levenshtein(base, brand) == 1:
                return brand, 1
    return None, None


def _official_cctlds(brand, official_domains):
    tlds = {o.rsplit(".", 1)[-1] for o in official_domains if len(o.rsplit(".", 1)[-1]) == 2}
    if REGIONAL_OFFICIAL.search(f"{brand}.tg"):
        tlds |= TYPO_CCTLDS
    return tlds & TYPO_CCTLDS


def _plausible_typo(name, brand, dist, reg):
    """Ecarte les mots ordinaires proches d'une marque : "emoney" ou
    "24money" ne sont pas des fautes sur "tmoney", "changemoney" pas sur
    "orangemoney". Une faute qui change la PREMIERE lettre n'est retenue que
    sous l'extension nationale de la marque (tmoney -> rmoney.tg) ; une
    distance de 2 exige les deux premieres lettres identiques."""
    if dist >= 2 and name[:2] != brand[:2]:
        return False
    if name[0] != brand[0] and len(name) <= len(brand):
        return reg.rsplit(".", 1)[-1] in TYPO_CCTLDS
    return True


def is_government_domain(domain: str) -> bool:
    return bool(GOV_SUFFIX.search(domain.lower()))


def check_fake_government(domain: str):
    """'service-public-gouv-tg.com', 'min-midt-gov.net', 'novissi.gouf.tg' :
    un site qui se dit gouvernemental hors des extensions reservees aux
    administrations (gouv.tg, gov.gh, .gov...)."""
    d = domain.lower().replace("www.", "")
    if is_government_domain(d):
        return None
    labels = d.split(".")
    # Extension gouvernementale deformee : "gouf.tg", "ggouv.tg", "gouv3.tg"
    if len(labels) >= 2:
        before_tld = labels[-2]
        if labels[-1] in TYPO_CCTLDS and before_tld not in ("gouv", "gov") and len(labels) >= 3 and (
                ("gouv" in before_tld) or
                (len(before_tld) <= 6 and before_tld not in ("go", "co", "do", "to", "so", "goo", "gob") and
                 (levenshtein(before_tld, "gouv") == 1 or levenshtein(before_tld, "gov") == 1))):
            return f"extension gouvernementale deformee (.{before_tld}.{labels[-1]})"
    # Seulement le nom principal : "meetny-gov.webex.com" est un vrai
    # sous-domaine de Webex, "min-midt-gov.net" un faux ministere.
    tokens = [t for t in re.split(r"[^a-z]+", registrable_domain(d).split(".")[0]) if t]
    if len(tokens) < 2:
        return None  # "government.bg" : un seul mot, peut-etre le vrai site
    for t in tokens:
        if t in GOV_TOKENS or (t.startswith("gouv") and len(t) <= 8):
            return f"se presente comme un site gouvernemental (« {t} ») hors d'une extension officielle"
    return None


def check_shortener_lookalike(domain: str):
    """'bit-ely.com' imite bit.ly : on croit voir un raccourcisseur connu."""
    d = domain.lower().replace("www.", "")
    if any(d == s or d.endswith("." + s) for s in URL_SHORTENERS):
        return None
    base = _norm_label(registrable_domain(d).split(".")[0])
    for name in SHORTENER_NAMES:
        if base != name and len(base) >= 4 and levenshtein(base, name) <= 1:
            return name
    return None


def strip_technical_labels(domain: str) -> str:
    """'0a8f...b0076.web-security-academy.net' -> 'web-security-academy.net'.
    Les identifiants generes par une machine en tete du nom ne disent rien
    de l'intention du site ; c'est le reste du nom qui compte. On ne le fait
    pas chez les hebergeurs gratuits ou n'importe qui cree un sous-domaine
    (pub-<hex>.r2.dev reste juge en entier)."""
    from url_model import FREE_HOSTING
    d = domain.lower().replace("www.", "")
    if any(d.endswith("." + h) for h in FREE_HOSTING):
        return d
    labels = d.split(".")
    reg_len = registrable_domain(d).count(".") + 1
    while len(labels) > reg_len and TECHNICAL_LABEL.fullmatch(labels[0]):
        labels = labels[1:]
    return ".".join(labels)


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

        fake_gov = check_fake_government(domain)
        if fake_gov:
            score += 0.35
            reasons.append(f"Faux site officiel : {fake_gov} — {domain}")

        lookalike = check_shortener_lookalike(domain)
        if lookalike:
            score += 0.30
            reasons.append(f"Imite le raccourcisseur de liens '{lookalike}' pour paraitre familier: {domain}")

        brand, dist = (None, None) if is_government_domain(domain) else check_typosquatting(domain)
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
        # Les identifiants techniques en tete du nom (labos, CDN) sont retires
        # avant d'interroger le modele et le test "nom aleatoire".
        judged = strip_technical_labels(domain) if not is_ip_literal(domain) else domain
        if not is_allowlisted_domain(domain) and not is_ip_literal(domain) and not is_government_domain(domain):
            model = load_url_model()
            if model is not None:
                p = model.score(judged)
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
        if not is_allowlisted_domain(domain) and not is_ip_literal(domain) and not is_government_domain(domain):
            label = judged.split(".")[0]
            if looks_randomly_generated(label):
                score += 0.20
                reasons.append(f"Nom de domaine a l'aspect genere aleatoirement ({label}) — signe frequent de site jetable/malveillant")

    return min(score, 1.0), reasons, domains

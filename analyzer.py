"""
Moteur d'analyse phishing : combine des regles explicables (heuristiques),
un module de forensic URL/domaine (typosquatting, punycode, etc.)
et un classifieur TF-IDF + Regression Logistique explicable.
"""
import re
import os
import unicodedata
import pickle
import numpy as np

from urlintel import analyze_urls, registrable_domain

MODEL_PATH = os.path.join(os.path.dirname(__file__), "model.pkl")

# --- Mots-cles et patterns suspects (contexte Togo / Mobile Money / francophone) ---
URGENCY_WORDS = [
    "urgent", "immediatement", "immediat", "dans 24h", "dans les 24 heures",
    "expire", "expiration", "derniere notification", "action requise",
    "sans delai", "des maintenant", "avant expiration", "bloque", "bloquee",
    "suspendu", "suspendue", "ferme dans", "date limite",
    # anglais
    "immediately", "within 24 hours", "will be blocked", "will be suspended",
    "account suspended", "account blocked", "final notice", "act now",
]

CREDENTIAL_REQUEST_WORDS = [
    "code pin", "code secret", "code otp", "coordonnees bancaires",
    "numero de carte", "cvv", "code flooz", "informations bancaires",
    "secret code", "bank details", "card number",
]

# Messages LEGITIMES d'operateurs et de banques : "ne partagez jamais votre
# code", "do not share this OTP"... Ils mentionnent un code mais pour mettre
# en garde. On n'en tient pas compte comme demande d'information sensible.
SECURITY_ADVICE_PATTERN = re.compile(
    r"(ne (le |la |les )?(partagez|communiquez|donnez|divulguez) jamais|ne (le |la |les )?(partagez|communiquez|donnez) pas|"
    r"never share|do not share|don'?t share|never give|n'?est jamais demande|will never ask|ne vous demandera jamais|"
    r"gardez (votre|ton|vos) (code|mot de passe|pin|codes)[^.]{0,20}(secret|confidentiel)|keep your (pin|code|password)[^.]{0,10}secret)",
    re.IGNORECASE,
)

# Patterns contextuels : "mot de passe"/"identifiant" ne sont suspects que combines
# a un verbe d'action (entrer, confirmer...), pas en simple mention ("ton mot de passe habituel")
CREDENTIAL_ACTION_PATTERN = re.compile(
    r"((entrez|entrer|confirmez|confirmer|saisissez|saisir|donnez|donner|"
    r"communiquez|communiquer|renseignez|renseigner|envoyez|envoyer|tapez|composez).{0,20}"
    r"(mot de passe|identifiant|code (secret|pin|otp|flooz|tmoney|momo|de confirmation|recu)|\bpin\b|\botp\b))|"
    r"((enter|confirm|send|type|share|give).{0,20}(password|\bpin\b|\botp\b|secret code|the code (you|we) sent))",
    re.IGNORECASE,
)

REWARD_SCAM_WORDS = [
    "felicitations", "vous avez gagne", "gagnant", "tirage", "pret sans garantie",
    "vous avez ete selectionne", "reclamer votre gain", "tu as ete selectionne",
    "donnees gratuites", "go gratuit", "cadeau", "subvention",
    "congratulations", "you have won", "you won", "claim your", "free data", "you have been selected",
]
# Faux sondages/anniversaires de marques, tres repandus en Afrique de l'Ouest
# et centrale : "Repondez a ce sondage et gagnez 35 000 FCFA"
REWARD_AMOUNT_PATTERN = re.compile(
    r"\b(gagne[rz]?|gagnez|recevez|obtenez|recois|win)\b[^.]{0,40}\d[\d .]*\s?(f ?cfa|fcfa|xof|xaf|francs?|euros?|go\b)",
    re.IGNORECASE,
)
SURVEY_WORDS = ["sondage", "questionnaire", "enquete", "survey"]

WRONG_TRANSFER_PATTERN = re.compile(
    r"((envoye|transfere|depose|sent|transferred)[^.]{0,40}(par erreur|by mistake|wrongly|in error))|"
    r"(erreur de (transfert|depot))|((renvoie|renvoyez|rembourse|remboursez|refund|send)[- ]?(moi|me|it|l'argent|back))",
    re.IGNORECASE,
)

JOB_SCAM_PATTERN = re.compile(
    r"(recrut\w*[^.]{0,30}\d[\d .]*\s?(jeunes|personnes|agents|stagiaires|enseignants|candidats))|"
    r"(lance (un|une) (grand |vaste )?(recrutement|campagne de recrutement))|"
    r"(travail a domicile|frais (d'inscription|de dossier))|(job offer|work from home|recruiting \d+)",
    re.IGNORECASE,
)

BUSINESS_SCAM_WORDS = [
    "virement urgent", "caution", "facture impayee",
    "nouveau compte", "avant 17h", "ne pas en parler", "arriere d'impot",
    "frais de douane", "salaire de", "wire transfer", "unpaid invoice",
]

# Demande de rappeler un numero de telephone ordinaire (arnaque par rappel) :
# l'escroc se fait passer pour une administration ou une banque et attend
# l'appel de la victime pour lui soutirer de l'argent ou des codes.
CALLBACK_PATTERN = re.compile(
    r"(rappel+e[rz]?|appele[rz]|appelez|contacte[rz]|joindre|call us|call back)[^.]{0,40}"
    r"(\+?\d{2,3}[ .-]?)?\d{2}[ .-]?\d{2}[ .-]?\d{2}[ .-]?\d{2}",
    re.IGNORECASE,
)
OFFICIAL_IMPERSONATION_WORDS = [
    "direction", "ministere", "cadastre", "conservation fonciere", "titre foncier", "impots",
    "otr", "douane", "police", "gendarmerie", "tribunal", "tresor", "presidence", "service client",
    "votre banque", "ministry", "customs",
]

SUSPICIOUS_LINK_PATTERNS = [
    r"bit\.ly", r"tinyurl", r"\.tk\b", r"\.xyz\b", r"\.info\b",
    r"secure-?login", r"verif(y|ication)?[-_]?account", r"update[-_]?account",
    r"-secure-", r"tax\.net", r"regularisation",
]

GENERIC_GREETING = ["cher client", "cher(e) utilisateur", "cher abonne", "cher(e) client"]


def _normalize_with_map(text: str):
    """Comme normalize_text, mais garde pour chaque caractere normalise sa
    position dans le texte d'origine : les regles tournent sur le texte
    normalise, et on peut quand meme surligner le passage exact dans le
    message tel que l'utilisateur l'a colle."""
    out, index = [], []
    prev_space = False
    for i, ch in enumerate(text):
        for c in unicodedata.normalize("NFD", ch.lower()):
            if unicodedata.category(c) == "Mn":
                continue
            if c.isspace():
                if prev_space:
                    continue
                c, prev_space = " ", True
            else:
                prev_space = False
            out.append(c)
            index.append(i)
    return "".join(out), index


def normalize_text(text: str) -> str:
    """Minuscules, sans accents, espaces normalises : "Immédiatement" et
    "immediatement" doivent declencher la meme regle."""
    return _normalize_with_map(text)[0]


def _word_spans(t: str, words):
    """Positions des mots-cles presents dans t. On prefere une occurrence
    en mot entier ("otr" ne doit pas surligner "votre")."""
    spans = []
    for w in words:
        found = [m.span() for m in re.finditer(r"(?<!\w)" + re.escape(w) + r"(?!\w)", t)]
        if not found and w in t:
            i = t.index(w)
            found = [(i, i + len(w))]
        spans.extend(found)
    return spans


def _pattern_spans(pattern, t: str):
    return [m.span() for m in pattern.finditer(t) if m.end() > m.start()]


def _rule_hits(t: str):
    """Regles explicables appliquees au texte NORMALISE t. Chaque indice
    trouve donne : sa categorie, son poids dans le score, la raison affichee
    et les passages du texte qui l'ont declenche."""
    hits = []

    def hit(key, weight, reason, spans):
        hits.append({"key": key, "weight": weight, "reason": reason, "spans": spans})

    security_advice = bool(SECURITY_ADVICE_PATTERN.search(t))

    urgency = []
    for w in URGENCY_WORDS:
        # "Ce code expire dans 5 minutes. Ne le partagez jamais" : message
        # de securite legitime, l'expiration n'y est pas une pression.
        if security_advice and w in ("expire", "expiration"):
            continue
        if w in t:
            # "action requise" precede d'une negation (aucune/pas/sans) = pas suspect
            if w == "action requise" and re.search(r"(aucune|pas d[e']|sans)\s+action\s+requise", t):
                continue
            urgency.append(w)
    if urgency:
        hit("urgency", 0.15, f"Langage d'urgence detecte (\"{urgency[0]}\")", _word_spans(t, urgency))

    if not security_advice:
        creds = [w for w in CREDENTIAL_REQUEST_WORDS if w in t]
        if creds:
            hit("credentials", 0.30, f"Demande d'information sensible (\"{creds[0]}\")", _word_spans(t, creds))

        if CREDENTIAL_ACTION_PATTERN.search(t):
            hit("credentials", 0.30, "Demande explicite de saisir ou d'envoyer un mot de passe, un code ou un PIN",
                _pattern_spans(CREDENTIAL_ACTION_PATTERN, t))

    if WRONG_TRANSFER_PATTERN.search(t):
        hit("wrong_transfer", 0.35,
            "Scenario du transfert « envoye par erreur » a rembourser — arnaque Mobile Money tres repandue",
            _pattern_spans(WRONG_TRANSFER_PATTERN, t))

    survey = [w for w in SURVEY_WORDS if w in t]
    survey_gain = re.search(r"gagne|cadeau|recevez|win|gift", t)
    if REWARD_AMOUNT_PATTERN.search(t) or (survey and survey_gain):
        spans = _pattern_spans(REWARD_AMOUNT_PATTERN, t)
        if survey and survey_gain:
            spans += _word_spans(t, survey) + [survey_gain.span()]
        hit("reward", 0.30, "Promesse d'argent ou de forfait gratuit (faux sondage, faux anniversaire de marque)", spans)

    if CALLBACK_PATTERN.search(t):
        spans = _pattern_spans(CALLBACK_PATTERN, t)
        officials = [w for w in OFFICIAL_IMPERSONATION_WORDS if w in t]
        if officials:
            hit("fake_official", 0.40,
                "Se presente comme une administration ou un service officiel et demande de rappeler un numero de telephone ordinaire — les vraies administrations ne procedent pas ainsi",
                spans + _word_spans(t, [w for w in officials if re.search(r"(?<!\w)" + re.escape(w) + r"(?!\w)", t)]))
        else:
            hit("callback", 0.15, "Demande de rappeler un numero de telephone", spans)

    if JOB_SCAM_PATTERN.search(t):
        hit("job", 0.30,
            "Annonce de recrutement massif ou d'emploi facile — schema frequent de fausse offre d'emploi",
            _pattern_spans(JOB_SCAM_PATTERN, t))

    rewards = [w for w in REWARD_SCAM_WORDS if w in t]
    if rewards:
        hit("reward", 0.20, f"Promesse de gain suspecte (\"{rewards[0]}\")", _word_spans(t, rewards))

    business = [w for w in BUSINESS_SCAM_WORDS if w in t]
    if business:
        hit("business", 0.20, f"Formulation typique d'arnaque professionnelle (\"{business[0]}\")", _word_spans(t, business))

    for pat in SUSPICIOUS_LINK_PATTERNS:
        if re.search(pat, t):
            spans = [m.span() for m in re.finditer(r"(?:https?://)?\S*(?:" + pat + r")\S*", t)]
            hit("link", 0.25, f"Lien/domaine suspect (motif: {pat})", spans)
            break

    greetings = [w for w in GENERIC_GREETING if w in t]
    if greetings:
        hit("greeting", 0.05, "Formule de salutation generique (non personnalisee)", _word_spans(t, greetings[:1]))

    if re.search(r"https?://[^\s]+", t) and ("compte" in t or "verif" in t or "connexion" in t):
        hit("link", 0.10, "Lien combine a une demande liee au compte",
            [m.span() for m in re.finditer(r"https?://[^\s]+", t)])

    return hits


def rule_based_score(text: str):
    hits = _rule_hits(normalize_text(text))
    score = sum(h["weight"] for h in hits)
    return min(score, 1.0), [h["reason"] for h in hits]


# --- Explications lisibles : une fiche par categorie d'indice ---------------
# Affichees dans « Vérifier un message » et renvoyees par /api/analyze. Le
# niveau (high/medium/low) donne la couleur du surlignage.
INDICATORS = {
    "community": ("high", "Signalé par la communauté FishGuard",
                  "Des utilisateurs de FishGuard ont déjà signalé ce lien, ce numéro ou ce message comme une arnaque, "
                  "et le signalement a été confirmé : il figure dans la liste noire FishGuard."),
    "credentials": ("high", "Demande de code secret",
                    "On vous demande un code PIN, un mot de passe ou le code reçu par SMS. Aucun opérateur ni aucune banque "
                    "ne le demande jamais : celui qui l'obtient peut vider votre compte."),
    "wrong_transfer": ("high", "« Envoyé par erreur »",
                       "Le faux transfert : l'escroc envoie un faux SMS de dépôt, puis vous supplie de « rembourser ». "
                       "Vérifiez votre solde réel avec le code USSD de votre opérateur, jamais à partir du message."),
    "fake_official": ("high", "Fausse administration",
                      "Le message se présente comme une administration ou un service officiel et demande de rappeler un "
                      "numéro de portable ordinaire. Les vraies administrations ne procèdent pas ainsi."),
    "fake_operator_number": ("high", "Numéro personnel déguisé en opérateur",
                             "Le message parle au nom de Flooz, TMoney, MoMo ou d'un opérateur, mais donne un numéro de "
                             "portable ordinaire. Les opérateurs n'utilisent que leurs numéros courts officiels."),
    "link": ("medium", "Lien suspect",
             "Le lien ne mène pas au site officiel : domaine imité, extension à risque ou adresse raccourcie qui cache "
             "la vraie destination. N'y entrez jamais vos identifiants."),
    "reward": ("medium", "Gain trop beau pour être vrai",
               "Faux sondage, faux anniversaire de marque, faux tirage : on vous promet de l'argent ou un forfait pour "
               "récupérer vos informations ou vous faire payer des « frais »."),
    "job": ("medium", "Fausse offre d'emploi",
            "Recrutement massif, travail facile, frais d'inscription : le schéma classique de la fausse offre d'emploi."),
    "business": ("medium", "Arnaque au virement ou à la facture",
                 "Virement urgent, facture impayée, nouveau compte bancaire, secret demandé : vérifiez toujours par un "
                 "autre moyen avant de payer."),
    "urgency": ("medium", "Pression du temps",
                "« Urgent », « bloqué », « sous 24h » : l'escroc vous presse pour vous empêcher de réfléchir ou de "
                "vérifier. Un vrai service vous laisse le temps."),
    "callback": ("low", "Numéro à rappeler",
                 "Le message vous demande d'appeler un numéro. Si vous ne connaissez pas l'expéditeur, cherchez vous-même "
                 "le numéro officiel."),
    "greeting": ("low", "Salutation impersonnelle",
                 "« Cher client » : l'expéditeur ne connaît pas votre nom. Votre opérateur ou votre banque, si."),
    "ml": ("low", "Vocabulaire typique des arnaques",
           "Notre modèle, entraîné sur plus de 5 600 messages réels, reconnaît ces mots comme fréquents dans les arnaques."),
}
_LEVEL_ORDER = {"high": 0, "medium": 1, "low": 2}

# Marques Mobile Money / operateurs et numero de portable ordinaire (Togo :
# 8 chiffres commencant par 7 ou 9, avec ou sans +228).
OPERATOR_WORDS = ["flooz", "tmoney", "t-money", "momo", "mobile money", "moov", "togocom", "togocel", "yas", "mixx", "mtn", "orange money", "wave"]
PERSONAL_NUMBER_PATTERN = re.compile(r"(?<!\d)(?:\+?228[ .-]?)?[79]\d[ .-]?\d{2}[ .-]?\d{2}[ .-]?\d{2}(?!\d)")

# Mots trop courants pour servir d'explication, meme si le modele les pese.
ML_EXTRA_STOPWORDS = {
    "sera", "seront", "etre", "avez", "avoir", "votre", "vos", "notre", "nos", "mon", "mes", "ton", "tes",
    "est", "sont", "ete", "cette", "this", "that", "your", "with", "have", "will", "from", "the", "and", "you",
    "compte", "account", "bonjour", "merci", "hello",
}

ADVICE = {
    "PHISHING": [
        "Ne répondez pas et ne cliquez sur aucun lien.",
        "Ne donnez jamais votre code PIN ni un code reçu par SMS, même à quelqu'un qui dit être un agent.",
        "Vérifiez votre solde ou votre compte avec le code USSD officiel de votre opérateur.",
        "Bloquez l'expéditeur, puis supprimez le message.",
    ],
    "SUSPECT": [
        "Ne cliquez pas et ne rappelez pas le numéro indiqué tout de suite.",
        "Contactez le service concerné par son numéro officiel, que vous cherchez vous-même.",
        "En cas de doute, montrez le message à un proche avant d'agir.",
    ],
    "LEGITIME": [
        "Rien d'inquiétant détecté, mais restez attentif : ne partagez jamais votre code PIN.",
    ],
}


def _to_original(spans, index, length):
    """Convertit des positions du texte normalise en positions du texte d'origine."""
    out = []
    for s, e in spans:
        if s >= e or s >= len(index):
            continue
        out.append((index[s], min(index[e - 1] + 1, length)))
    return out


def _segments(text, marks):
    """Decoupe le texte en morceaux, chacun surligne (cle d'indice) ou non.
    En cas de chevauchement, l'indice le plus grave l'emporte. On renvoie des
    morceaux de texte plutot que des positions : en JavaScript, les emojis
    decaleraient des positions calculees en Python."""
    owner = [None] * len(text)
    # Du moins grave au plus grave ; un lien reste surligne d'un seul tenant
    # (la marque imitee dans "flooz-verif.xyz" fait partie du lien).
    # Un passage signale par la communaute garde sa propre couleur.
    order = lambda m: (m[0] == "community", m[0] == "link", -_LEVEL_ORDER[INDICATORS[m[0]][0]])
    for key, spans in sorted(marks, key=order):
        for s, e in spans:
            for i in range(s, e):
                owner[i] = key
    segs = []
    for i, ch in enumerate(text):
        if segs and segs[-1]["k"] == owner[i]:
            segs[-1]["t"] += ch
        else:
            segs.append({"t": ch, "k": owner[i]})
    return segs


def explain_message(text, hits, url_reasons, domains, ml_words, label, community=None):
    """Fiches d'explication et texte surligne pour un message analyse."""
    t, index = _normalize_with_map(text)
    by_key = {}
    if community:
        entry = by_key.setdefault("community", {"spans": [], "details": []})
        for match in community:
            for piece in match.get("extraits", []):
                needle = normalize_text(piece)
                if needle:
                    entry["spans"] += [m.span() for m in re.finditer(re.escape(needle), t)]
    for h in hits:
        entry = by_key.setdefault(h["key"], {"spans": [], "details": []})
        entry["spans"] += h["spans"]
        entry["details"].append(h["reason"])

    # Liens juges suspects par l'analyse forensique du domaine
    if url_reasons:
        entry = by_key.setdefault("link", {"spans": [], "details": []})
        entry["details"] += url_reasons
        for d in domains:
            entry["spans"] += [m.span() for m in re.finditer(r"(?:https?://)?\S*" + re.escape(d) + r"\S*", t)]

    # Numero de portable ordinaire dans un message qui parle au nom d'un
    # operateur. Seulement pour expliquer un message deja suspect : un vrai
    # recu Flooz mentionne aussi le numero de l'envoyeur.
    # Un particulier qui ecrit a la premiere personne (faux transfert) ne
    # se fait pas passer pour l'operateur : on ne le signale pas ici.
    first_person = re.search(r"(?<!\w)(je|j'|moi)(?!\w)", t)
    if label != "LEGITIME" and not first_person and "wrong_transfer" not in by_key:
        ops = [w for w in OPERATOR_WORDS if re.search(r"(?<!\w)" + re.escape(w) + r"(?!\w)", t)]
        numbers = _pattern_spans(PERSONAL_NUMBER_PATTERN, t)
        if ops and numbers:
            by_key.setdefault("fake_operator_number", {"spans": [], "details": []})["spans"] += numbers + _word_spans(t, ops)

    if ml_words:
        # Seulement les mots que les regles n'ont pas deja expliques.
        taken = [s for e in by_key.values() for s in e["spans"]]
        spans = []
        for w in ml_words:
            if w in ML_EXTRA_STOPWORDS or len(w) < 4:
                continue
            for m in re.finditer(r"(?<!\w)" + re.escape(w) + r"(?!\w)", t):
                if not any(m.start() < e and s < m.end() for s, e in taken):
                    spans.append(m.span())
        if spans:
            by_key.setdefault("ml", {"spans": [], "details": []})["spans"] += spans

    indicators, marks = [], []
    for key in sorted(by_key, key=lambda k: _LEVEL_ORDER[INDICATORS[k][0]]):
        level, title, why = INDICATORS[key]
        spans = sorted(set(_to_original(by_key[key]["spans"], index, len(text))))
        excerpts, seen = [], set()
        for s, e in spans:
            piece = text[s:e].strip()
            if piece and piece.lower() not in seen:
                seen.add(piece.lower())
                excerpts.append(piece)
        indicators.append({"key": key, "level": level, "title": title, "why": why, "excerpts": excerpts[:4]})
        marks.append((key, spans))

    return indicators, _segments(text, marks), ADVICE[label]


# Expediteurs de services connus qui envoient des notifications automatiques
# (souvenirs OneDrive, alertes de connexion Google, recus Apple...). Leur
# vocabulaire marketing ("vos souvenirs de ce jour", "mettez a jour vos
# preferences") ressemble a celui des arnaques pour le modele statistique,
# entraine surtout sur des SMS. Pour ces expediteurs, le modele seul ne
# suffit plus a alerter : il faut un indice concret (regle, lien douteux,
# liste noire). Une usurpation qui demande un mot de passe ou pointe vers un
# faux site reste donc detectee. Jamais de messagerie grand public ici
# (gmail.com, outlook.com, live.com, yahoo.com, icloud.com...) : n'importe
# qui peut y ouvrir une adresse.
TRUSTED_SENDER_DOMAINS = {
    # Grands services
    "onedrive.com", "microsoft.com", "office.com", "office365.com", "microsoftonline.com",
    "google.com", "youtube.com", "apple.com", "linkedin.com", "github.com",
    "facebookmail.com", "amazon.com", "amazon.fr", "paypal.com", "paypal.fr",
    "netflix.com", "spotify.com", "dropbox.com", "zoom.us", "slack.com",
    # Banques et operateurs de la region (domaines verifies sur leurs sites
    # officiels ; ne rien ajouter sans verification : un domaine faux ou
    # expire ici pourrait etre achete par un escroc).
    "ecobank.com", "orabank.net", "ubagroup.com", "uba.tg", "coris.bank",
    "bank-of-africa.net", "togocom.tg", "yas.tg", "mixx.tg", "moov-africa.tg",
    "tmoney.tg", "flooz.tg", "brvm.org", "wave.com", "mtn.com",
}


def sender_domain(sender) -> str:
    m = re.search(r"@([a-z0-9.-]+\.[a-z]{2,})>?\s*$", (sender or "").strip().lower())
    return m.group(1) if m else ""


def is_trusted_sender(sender) -> bool:
    d = sender_domain(sender)
    return bool(d) and any(d == t or d.endswith("." + t) for t in TRUSTED_SENDER_DOMAINS)


def _same_org(a: str, b: str) -> bool:
    if not a or not b or "." not in a or "." not in b:
        return False
    return a == b or a.endswith("." + b) or b.endswith("." + a)


# Messageries grand public : n'importe qui y ouvre une adresse, un DMARC
# reussi n'y prouve donc rien sur l'identite de l'expediteur.
FREE_MAIL_PROVIDERS = re.compile(
    r"(^|\.)(gmail\.com|googlemail\.com|yahoo\.[a-z.]+|ymail\.com|hotmail\.[a-z.]+|outlook\.[a-z.]+|"
    r"live\.[a-z.]+|msn\.com|icloud\.com|me\.com|mac\.com|aol\.com|gmx\.[a-z.]+|proton\.me|"
    r"protonmail\.com|pm\.me|yandex\.[a-z.]+|mail\.ru|zoho\.com|zohomail\.com|laposte\.net|"
    r"orange\.fr|free\.fr|sfr\.fr|tutanota\.com|tuta\.io|mail\.com|email\.com)$")


def _clean_sender_domain(domain: str) -> bool:
    """Le domaine de l'expediteur lui-meme n'a rien de suspect pour l'analyse
    forensique (pas de sosie de marque, pas de faux site officiel, pas de
    nom genere ou d'extension a risque)."""
    score, reasons, _ = analyze_urls(f"https://{domain}/")
    # Le seul avis faible du modele de domaines (« ressemble a des domaines
    # de phishing connus ») ne suffit pas a douter d'un expediteur que la
    # messagerie a authentifie : railway.app, par exemple, le declenche.
    strong = [r for r in reasons if not r.startswith("Domaine ressemblant a des domaines de phishing connus")]
    return not strong and score <= 0.15


def sender_trust(sender, auth=None) -> str:
    """Ce que l'on sait de l'expediteur d'un email.

    auth : resultat d'authentification lu par l'extension dans l'en-tete
    Authentication-Results pose par Gmail ({"dmarc": "pass", "domain": ...}).
    - "verified" : domaine officiel ET DMARC reussi pour ce domaine ;
    - "official" : domaine officiel, authentification inconnue ;
    - "spoofed"  : domaine officiel mais DMARC en echec (usurpation) ;
    - "authenticated" : autre domaine, DMARC reussi, domaine sans rien de
      suspect et hors messagerie grand public (Render, Vercel, Stripe...) :
      l'expediteur est bien celui qu'il dit, reste a juger le contenu ;
    - "unknown"  : tout le reste (domaine inconnu ou sosie, ex. ecobank-securite.com).
    """
    auth = auth if isinstance(auth, dict) else {}
    dmarc = str(auth.get("dmarc", "")).lower()
    auth_domain = str(auth.get("domain", "")).lower().strip()
    domain = sender_domain(sender)
    if not is_trusted_sender(sender):
        if (dmarc == "pass" and _same_org(domain, auth_domain) and not FREE_MAIL_PROVIDERS.search(domain)
                and _clean_sender_domain(domain)):
            return "authenticated"
        return "unknown"
    if dmarc == "fail":
        return "spoofed"
    if dmarc == "pass" and _same_org(domain, auth_domain):
        return "verified"
    return "official"


# Domaines de suivi des plateformes d'envoi d'emails (SendGrid, Amazon SES,
# HubSpot, Mailchimp...). Presque tous les emails commerciaux font passer
# leurs liens par eux ; leurs noms generes (u1234567.ct.sendgrid.net) ne
# disent rien de la destination, on ne les juge donc pas.
EMAIL_TRACKING_DOMAINS = (
    "sendgrid.net", "awstrack.me", "hubspotemail.net", "hubspotlinks.com", "hs-sites.com",
    "list-manage.com", "mailchi.mp", "mcusercontent.com", "mandrillapp.com", "rs6.net",
    "mailgun.org", "sparkpostmail.com", "exacttarget.com", "createsend.com", "cmail19.com",
    "cmail20.com", "customeriomail.com", "customer.io", "mjt.lu", "sendibt3.com", "sendibm1.com",
    "brevo.com", "sendinblue.com", "mailjet.com", "substack.com", "convertkit-mail.com",
    "klaviyomail.com", "klclick.com", "postmarkapp.com", "mailerlite.com", "mlsend.com",
    "salesforce.com", "marketo.com", "mktoweb.com", "braze.com", "braze.eu", "iterable.com",
)


def _hidden_links(links):
    """Adresses des liens du message envoyees par l'extension (origine
    seulement, sans chemin ni parametres), hors domaines de suivi."""
    out = []
    for link in (links or [])[:30]:
        m = re.fullmatch(r"(https?)://([a-z0-9.-]{1,253})/?", str(link).strip().lower())
        if not m:
            continue
        host = m.group(2)
        if any(host == d or host.endswith("." + d) for d in EMAIL_TRACKING_DOMAINS):
            continue
        out.append(f"{m.group(1)}://{host}/")
    return list(dict.fromkeys(out))


SOFT_FOR_AUTHENTICATED = {"urgency", "greeting", "link", "callback", "fake_official"}


def _soft_for_authenticated(hit) -> bool:
    # "reward" a 0,20 = simple mot ("felicitations", "gagnant") ; a 0,30 =
    # somme d'argent ou faux sondage, qui reste un schema d'arnaque.
    return hit["key"] in SOFT_FOR_AUTHENTICATED or (hit["key"] == "reward" and hit["weight"] < 0.3)


def is_known_scam_scenario(text: str) -> bool:
    t = normalize_text(text)
    if re.search(r"par erreur|by mistake|wrongly|in error|erreur de (transfert|depot)", t) and \
            re.search(r"envoy|transf|depos|sent|credit|recu|money|argent|fcfa|\d", t):
        return True
    return bool(CALLBACK_PATTERN.search(t) and any(w in t for w in OFFICIAL_IMPERSONATION_WORDS))


class PhishingAnalyzer:
    def __init__(self):
        self.model = None
        self.vectorizer = None
        if os.path.exists(MODEL_PATH):
            with open(MODEL_PATH, "rb") as f:
                data = pickle.load(f)
                self.model = data["model"]
                self.vectorizer = data["vectorizer"]

    FRENCH_STOPWORDS = {
        "le", "la", "les", "de", "du", "des", "un", "une", "et", "est", "ou", "où",
        "dans", "pour", "sur", "avec", "ce", "ces", "cette", "son", "sa", "ses",
        "que", "qui", "ne", "pas", "vous", "nous", "il", "elle", "se", "au", "aux",
        "en", "par", "plus", "tout", "tous", "http", "com", "www",
    }

    def _top_contributing_words(self, text: str, top_n: int = 3):
        """Retourne les mots/bi-grammes du texte qui ont le plus pousse le score ML vers 'phishing'."""
        if self.model is None or self.vectorizer is None:
            return []
        X = self.vectorizer.transform([text])
        coefs = self.model.coef_[0]
        feature_names = self.vectorizer.get_feature_names_out()
        nonzero_idx = X.nonzero()[1]
        if len(nonzero_idx) == 0:
            return []
        contributions = []
        for i in nonzero_idx:
            name = feature_names[i]
            # Vectoriseur combine (mots "w__..." + caracteres "c__...") : seuls
            # les mots sont lisibles par un humain, on n'explique qu'avec eux.
            if "__" in name:
                kind, name = name.split("__", 1)
                if kind != "w":
                    continue
            contributions.append((name, X[0, i] * coefs[i]))
        contributions.sort(key=lambda x: x[1], reverse=True)
        top_terms = []
        for term, weight in contributions:
            if weight <= 0:
                continue
            words_in_term = term.split()
            if all(w in self.FRENCH_STOPWORDS or w in ML_EXTRA_STOPWORDS or len(w) <= 2 for w in words_in_term):
                continue
            top_terms.append(term)
            if len(top_terms) == top_n:
                break
        return top_terms

    def analyze(self, text: str, channel: str = "email", url_only: bool = False, community=None, sender=None, sender_auth=None, links=None):
        """url_only=True : le texte fourni est un LIEN BRUT (pas un message),
        par exemple verifie via /check-url ou intercepte au clic par
        l'extension (global-guard.js). Dans ce cas, on n'applique ni les
        regles textuelles (urgence, demande de mot de passe, etc. - concues
        pour un message, pas une URL) ni le modele ML (entraine sur des
        corps de message, pas des chaines d'URL) : une URL de moteur de
        recherche/redirection peut contenir des mots comme "connexion" dans
        ses parametres sans etre suspecte pour autant. Seule l'analyse
        forensique du domaine lui-meme (typosquatting, TLD a risque, IP
        litterale...) s'applique."""
        if url_only:
            url_score, url_reasons, domains = analyze_urls(text)
            final_score = url_score
            reasons = list(url_reasons)
            ml_score = None
        else:
            hits = _rule_hits(normalize_text(text))
            rule_score = min(sum(h["weight"] for h in hits), 1.0)
            reasons = [h["reason"] for h in hits]

            # Les liens caches derriere un bouton (« Vérifier mon compte »)
            # n'apparaissent pas dans le texte : l'extension les envoie a part.
            # Ceux qui menent au domaine meme d'un expediteur authentifie
            # (url6377.updates.claude.com pour Claude) ne sont pas juges.
            trust = sender_trust(sender, sender_auth)
            own = registrable_domain(sender_domain(sender)) if trust in ("verified", "authenticated") else None
            hidden = [l for l in _hidden_links(links)
                      if not (own and registrable_domain(l.split("/")[2]) == own)]
            url_score, url_reasons, domains = analyze_urls(text + "\n" + " ".join(hidden))
            rule_score = min(rule_score + url_score, 1.0)
            reasons.extend(url_reasons)

            ml_score = None
            ml_words = []
            # Expediteur officiel (banque, operateur, grand service) : voir
            # TRUSTED_SENDER_DOMAINS et sender_trust().
            strong = bool(url_reasons or community or any(h["key"] == "credentials" for h in hits))
            relaxed = trust in ("verified", "official", "authenticated") and not strong
            if relaxed and trust != "authenticated":
                # Une vraie banque ecrit "si vous n'etes pas a l'origine de
                # cette operation, appelez immediatement le ..." : ces formules
                # ne prouvent rien venant d'elle. Le modele statistique non plus.
                hits = [h for h in hits if h["key"] == "credentials"]
                rule_score = min(sum(h["weight"] for h in hits) + url_score, 1.0)
                reasons = [h["reason"] for h in hits] + list(url_reasons)

            if relaxed and trust == "authenticated":
                # Expediteur authentifie hors liste officielle : les formules
                # de service client (urgence, « Cher client », rappeler le
                # service client, lien vers le compte) ne prouvent rien ; un
                # schema d'arnaque (emploi, gain chiffre, faux transfert,
                # facture) compte toujours.
                hits = [h for h in hits if not _soft_for_authenticated(h)]
                rule_score = min(sum(h["weight"] for h in hits) + url_score, 1.0)
                reasons = [h["reason"] for h in hits] + list(url_reasons)

            if self.model is not None and not relaxed:
                X = self.vectorizer.transform([text])
                proba = self.model.predict_proba(X)[0]
                ml_score = float(proba[1])

            if ml_score is not None:
                final_score = 0.5 * rule_score + 0.5 * ml_score
                # Un scenario d'arnaque connu et tres specifique (transfert
                # "envoye par erreur", fausse administration qui demande de
                # rappeler) ne doit pas etre annule par le modele statistique :
                # le message reste au moins SUSPECT.
                if is_known_scam_scenario(text):
                    final_score = max(final_score, 0.35)
                if ml_score >= 0.45:
                    top_words = self._top_contributing_words(text)
                    ml_words = top_words
                    if top_words:
                        reasons.append(f"Modele ML — mots les plus suspects: {', '.join(top_words)} (score: {ml_score:.2f})")
                    else:
                        reasons.append(f"Score du modele ML (TF-IDF): {ml_score:.2f}")
            else:
                final_score = rule_score

            domain = sender_domain(sender)
            if relaxed and trust == "authenticated":
                # Expediteur authentifie mais pas dans la liste officielle :
                # les formules de service client ne comptent qu'a moitie et
                # ne depassent jamais « Prudence ».
                final_score = min(final_score, 0.45)
                reasons.append(f"Expediteur authentifie par la messagerie ({domain}) et aucun indice concret d'arnaque")
            elif relaxed and trust == "verified":
                reasons.append(f"Expediteur verifie par la messagerie ({domain}) et aucun indice concret d'arnaque")
            elif relaxed:
                # Adresse officielle mais authenticite inconnue : jamais plus
                # que « Prudence ».
                final_score = min(final_score, 0.45)
                if is_known_scam_scenario(text):
                    final_score = max(final_score, 0.35)
                reasons.append(f"Adresse officielle ({domain}) et aucun indice concret d'arnaque")
            elif trust == "spoofed":
                final_score = max(final_score, 0.6)
                reasons.insert(0, f"Se presente comme {domain}, mais la messagerie n'a pas pu verifier "
                                  f"cet expediteur (authentification DMARC en echec)")

        # Liste noire communautaire (fiches confirmees, voir signalements.py) :
        # un lien, un numero ou un message deja confirme comme arnaque par
        # plusieurs utilisateurs ou par la moderation suffit a conclure.
        if community:
            final_score = max(final_score, 0.9)

        if final_score >= 0.55:
            label = "PHISHING"
        elif final_score >= 0.30:
            label = "SUSPECT"
        else:
            label = "LEGITIME"

        if not reasons:
            reasons.append("Aucun indicateur de risque detecte")

        result = {
            "channel": channel,
            "text": text,
            "score": round(final_score, 2),
            "label": label,
            "reasons": reasons,
            "domains": domains,
        }
        if not url_only:
            # Explication lisible : fiches par indice + texte surligne.
            result["indicators"], result["segments"], result["advice"] = explain_message(
                text, hits, url_reasons, domains, ml_words, label, community)
        return result

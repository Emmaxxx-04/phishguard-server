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

from urlintel import analyze_urls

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


def normalize_text(text: str) -> str:
    """Minuscules, sans accents, espaces normalises : "Immédiatement" et
    "immediatement" doivent declencher la meme regle."""
    t = unicodedata.normalize("NFD", text.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", t)


def rule_based_score(text: str):
    t = normalize_text(text)
    reasons = []
    score = 0.0
    security_advice = bool(SECURITY_ADVICE_PATTERN.search(t))

    for w in URGENCY_WORDS:
        # "Ce code expire dans 5 minutes. Ne le partagez jamais" : message
        # de securite legitime, l'expiration n'y est pas une pression.
        if security_advice and w in ("expire", "expiration"):
            continue
        if w in t:
            # "action requise" precede d'une negation (aucune/pas/sans) = pas suspect
            if w == "action requise" and re.search(r"(aucune|pas d[e']|sans)\s+action\s+requise", t):
                continue
            score += 0.15
            reasons.append(f"Langage d'urgence detecte (\"{w}\")")
            break

    if not security_advice:
        for w in CREDENTIAL_REQUEST_WORDS:
            if w in t:
                score += 0.30
                reasons.append(f"Demande d'information sensible (\"{w}\")")
                break

        if CREDENTIAL_ACTION_PATTERN.search(t):
            score += 0.30
            reasons.append("Demande explicite de saisir ou d'envoyer un mot de passe, un code ou un PIN")

    if WRONG_TRANSFER_PATTERN.search(t):
        score += 0.35
        reasons.append("Scenario du transfert « envoye par erreur » a rembourser — arnaque Mobile Money tres repandue")

    if REWARD_AMOUNT_PATTERN.search(t) or (any(w in t for w in SURVEY_WORDS) and re.search(r"gagne|cadeau|recevez|win|gift", t)):
        score += 0.30
        reasons.append("Promesse d'argent ou de forfait gratuit (faux sondage, faux anniversaire de marque)")

    if CALLBACK_PATTERN.search(t):
        if any(w in t for w in OFFICIAL_IMPERSONATION_WORDS):
            score += 0.40
            reasons.append("Se presente comme une administration ou un service officiel et demande de rappeler un numero de telephone ordinaire — les vraies administrations ne procedent pas ainsi")
        else:
            score += 0.15
            reasons.append("Demande de rappeler un numero de telephone")

    if JOB_SCAM_PATTERN.search(t):
        score += 0.30
        reasons.append("Annonce de recrutement massif ou d'emploi facile — schema frequent de fausse offre d'emploi")

    for w in REWARD_SCAM_WORDS:
        if w in t:
            score += 0.20
            reasons.append(f"Promesse de gain suspecte (\"{w}\")")
            break

    for w in BUSINESS_SCAM_WORDS:
        if w in t:
            score += 0.20
            reasons.append(f"Formulation typique d'arnaque professionnelle (\"{w}\")")
            break

    for pat in SUSPICIOUS_LINK_PATTERNS:
        if re.search(pat, t):
            score += 0.25
            reasons.append(f"Lien/domaine suspect (motif: {pat})")
            break

    for w in GENERIC_GREETING:
        if w in t:
            score += 0.05
            reasons.append("Formule de salutation generique (non personnalisee)")
            break

    if re.search(r"https?://[^\s]+", t) and ("compte" in t or "verif" in t or "connexion" in t):
        score += 0.10
        reasons.append("Lien combine a une demande liee au compte")

    return min(score, 1.0), reasons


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
            if all(w in self.FRENCH_STOPWORDS or len(w) <= 2 for w in words_in_term):
                continue
            top_terms.append(term)
            if len(top_terms) == top_n:
                break
        return top_terms

    def analyze(self, text: str, channel: str = "email", url_only: bool = False):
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
            rule_score, reasons = rule_based_score(text)

            url_score, url_reasons, domains = analyze_urls(text)
            rule_score = min(rule_score + url_score, 1.0)
            reasons.extend(url_reasons)

            ml_score = None
            if self.model is not None:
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
                    if top_words:
                        reasons.append(f"Modele ML — mots les plus suspects: {', '.join(top_words)} (score: {ml_score:.2f})")
                    else:
                        reasons.append(f"Score du modele ML (TF-IDF): {ml_score:.2f}")
            else:
                final_score = rule_score

        if final_score >= 0.55:
            label = "PHISHING"
        elif final_score >= 0.30:
            label = "SUSPECT"
        else:
            label = "LEGITIME"

        if not reasons:
            reasons.append("Aucun indicateur de risque detecte")

        return {
            "channel": channel,
            "text": text,
            "score": round(final_score, 2),
            "label": label,
            "reasons": reasons,
            "domains": domains,
        }

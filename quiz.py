"""
Mini-quiz pedagogique apres un verdict « arnaque ».

Apres une analyse classee PHISHING (message, lien ou QR code verifie sur le
site), FishGuard propose 2 ou 3 questions courtes construites a partir des
indices reellement trouves : la ruse employee, le passage ou le vrai domaine
qui trahit l'arnaque, puis le bon reflexe a avoir. Le but est que
l'utilisateur sache reperer seul la prochaine arnaque du meme type.

Rien n'est stocke a la creation du quiz : les bonnes reponses voyagent dans
un jeton chiffre (Fernet, cle derivee de SECRET_KEY) remis au navigateur, et
illisible pour lui. Seul le resultat de chaque reponse (juste / faux) est
enregistre, une seule fois par question, pour le score de vigilance.
"""
import hashlib
import json
import random
import re
from datetime import datetime

from flask import jsonify, request
from cryptography.fernet import InvalidToken

from urlintel import KNOWN_BRANDS, check_typosquatting, is_ip_literal, registrable_domain

DUREE_JETON_SECONDES = 2 * 60 * 60
APERCU_MAX = 70
_rng = random.SystemRandom()

# La ruse, dite en mots simples (et pas avec le titre exact de la fiche
# « Pourquoi ? », pour que la question demande de comprendre, pas de recopier).
RUSES = {
    "credentials": "Te faire donner ton code secret, ton PIN ou le code reçu par SMS",
    "wrong_transfer": "Te faire « rembourser » un transfert qui n'a jamais eu lieu",
    "fake_official": "Se faire passer pour une administration et te faire rappeler un numéro",
    "fake_operator_number": "Parler au nom de ton opérateur depuis un numéro de portable ordinaire",
    "link": "T'envoyer sur un faux site qui imite un vrai",
    "reward": "Te promettre un gain pour obtenir tes informations ou des « frais »",
    "job": "Te proposer un emploi facile contre des frais d'inscription",
    "business": "Te faire payer une fausse facture ou sur un nouveau compte bancaire",
    "urgency": "Te presser pour que tu agisses sans vérifier",
}
# Fausses pistes plausibles quand la ruse n'est pas dans le message.
RUSES_LIEN = {
    "marque": "Il reprend le nom d'une marque connue dans un domaine qui n'est pas le sien",
    "extension": "Son extension de domaine est très utilisée par les arnaques (.xyz, .top, .tk…)",
    "raccourci": "C'est un lien raccourci qui cache sa vraie destination",
    "ip": "Il mène à une adresse IP brute au lieu d'un nom de site",
    "punycode": "Il utilise des lettres déguisées pour imiter un nom connu",
    "sous_domaines": "Il empile les sous-domaines pour faire croire à un site officiel",
}
EXPLICATIONS_LIEN = {
    "marque": "Le nom de la marque apparaît dans l'adresse, mais le site appartient à quelqu'un d'autre. Seul le vrai domaine compte.",
    "extension": "Ces extensions coûtent presque rien et sont très prisées des escrocs. Une banque ou un opérateur ne les utilise pas.",
    "raccourci": "Un lien raccourci (bit.ly…) masque l'adresse réelle : impossible de savoir où il mène avant de cliquer.",
    "ip": "Un vrai service a un nom de domaine. Une suite de chiffres à la place est un signal d'alarme.",
    "punycode": "Certaines lettres d'autres alphabets ressemblent aux nôtres. Le site imite un nom connu lettre par lettre.",
    "sous_domaines": "Les escrocs mettent un nom connu au début de l'adresse. Le vrai domaine est toujours à la fin.",
}

# Le bon reflexe, par type d'indice. (question, bonne reponse, 2 mauvaises, explication)
REFLEXES = {
    "credentials": (
        "Un « agent » te demande le code reçu par SMS pour débloquer ton compte. Que fais-tu ?",
        "Je refuse : aucun agent n'a besoin de ce code",
        ["Je le donne s'il connaît mon nom et mon numéro", "Je le donne par appel plutôt que par SMS"],
        "Ce code sert à valider une opération sur ton compte. Celui qui l'obtient peut le vider, quel que soit le canal.",
    ),
    "wrong_transfer": (
        "Quelqu'un dit t'avoir envoyé de l'argent par erreur et te demande de le renvoyer. Premier réflexe ?",
        "Vérifier mon solde réel avec le code USSD de mon opérateur",
        ["Renvoyer la somme pour rendre service", "Rappeler la personne pour en savoir plus"],
        "Le SMS de dépôt est un faux. Ton vrai solde, consulté par le code USSD officiel, montre qu'aucun argent n'est arrivé.",
    ),
    "fake_official": (
        "Une administration te demande de la rappeler sur un numéro de portable. Que fais-tu ?",
        "Je cherche moi-même son numéro officiel",
        ["Je rappelle le numéro du message", "Je réponds par SMS avec mes informations"],
        "Une vraie administration a des numéros et des adresses officiels, que tu peux trouver toi-même.",
    ),
    "fake_operator_number": (
        "D'où ton opérateur Mobile Money t'écrit-il ?",
        "D'un numéro court ou d'un nom officiel",
        ["D'un numéro de portable ordinaire", "D'un compte WhatsApp personnel"],
        "Les opérateurs n'écrivent que depuis leurs numéros courts. Un numéro à 8 chiffres est celui d'un particulier.",
    ),
    "link": (
        "Avant d'ouvrir un lien reçu par message, que vérifies-tu ?",
        "Que le domaine, juste avant le premier « / », est celui du site officiel",
        ["Que l'adresse commence par https", "Que la page affiche le logo de la marque"],
        "Le cadenas https et le logo se copient en deux minutes. Seul le domaine dit à qui appartient le site.",
    ),
    "reward": (
        "« Félicitations, tu as gagné 26 000 FCFA ! » : quelle est la bonne réaction ?",
        "J'ignore : on ne gagne pas à un jeu auquel on n'a pas participé",
        ["Je réponds vite avant la fin de l'offre", "Je paie les petits frais pour recevoir le gain"],
        "Le gain n'existe pas. Le but est de récupérer tes informations ou de te faire payer des « frais ».",
    ),
    "job": (
        "Une offre d'emploi demande des frais d'inscription. C'est…",
        "Un signe d'arnaque : un vrai employeur ne fait pas payer",
        ["Normal pour réserver sa place", "Acceptable si le montant est faible"],
        "Un recrutement sérieux ne coûte rien au candidat. Les frais demandés sont le but de l'arnaque.",
    ),
    "business": (
        "Un fournisseur annonce un nouveau compte bancaire et demande un virement urgent. Que fais-tu ?",
        "Je l'appelle sur un numéro que je connais déjà pour vérifier",
        ["Je paie sur le nouveau compte", "Je réponds au message pour confirmer"],
        "Si sa messagerie est piratée, répondre au message tombe sur l'escroc. Vérifie par un autre canal.",
    ),
    "urgency": (
        "Pourquoi un message te donne-t-il « 24 h avant blocage » ?",
        "Pour t'empêcher de réfléchir et de vérifier",
        ["Parce que la loi l'oblige à prévenir", "Parce que ton compte est vraiment menacé"],
        "La pression du temps est l'arme n°1 des escrocs. Un vrai service te laisse le temps de vérifier.",
    ),
    "_defaut": (
        "Un message te semble douteux. Quel est le meilleur réflexe ?",
        "Contacter le service concerné par son numéro officiel",
        ["Répondre au message pour demander des détails", "Cliquer pour voir de quoi il s'agit"],
        "Répondre ou cliquer confirme à l'escroc que ton numéro est actif. Passe toujours par un canal que tu connais.",
    ),
}
REFLEXE_DE = {"callback": "fake_official", "greeting": "_defaut", "community": "_defaut", "ml": "_defaut"}


def _now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _court(texte, n=APERCU_MAX):
    texte = re.sub(r"\s+", " ", texte or "").strip()
    return texte if len(texte) <= n else texte[: n - 1].rstrip() + "…"


def _question(texte, bonne, mauvaises, explication, kind):
    options = [bonne] + list(mauvaises)
    _rng.shuffle(options)
    return {"q": texte, "options": options, "bonne": options.index(bonne), "explication": explication, "kind": kind}


def _nom_marque(brand):
    return {"tmoney": "TMoney", "uba": "UBA", "otr": "l'OTR", "dhl": "DHL", "ems": "EMS", "brvm": "la BRVM",
            "whatsapp": "WhatsApp", "paypal": "PayPal"}.get(brand, brand.capitalize())


# ---------------------------------------------------------------------------
# Questions sur un lien
# ---------------------------------------------------------------------------
def _types_lien(reasons):
    """Ce qui trahit un lien, d'apres les raisons de urlintel.analyze_urls."""
    trouves = []
    for r in reasons:
        r = r.lower()
        if "imite le nom de la marque" in r or "typosquatting" in r:
            trouves.append("marque")
        elif "extension de domaine a risque" in r:
            trouves.append("extension")
        elif "raccourcisseur" in r:
            trouves.append("raccourci")
        elif "adresse ip brute" in r:
            trouves.append("ip")
        elif "punycode" in r:
            trouves.append("punycode")
        elif "sous-domaines" in r:
            trouves.append("sous_domaines")
    return list(dict.fromkeys(trouves))


def question_ruse_lien(reasons, sans_marque=False):
    types = _types_lien(reasons)
    # La marque imitee fait deja l'objet de la question sur le vrai domaine.
    if sans_marque and len(types) > 1:
        types = [t for t in types if t != "marque"]
    if not types:
        return None
    ordre = ["marque", "punycode", "ip", "raccourci", "extension", "sous_domaines"]
    bon = min(types, key=ordre.index)
    autres = [k for k in RUSES_LIEN if k not in types]
    _rng.shuffle(autres)
    return _question("Lequel de ces signes trahit ce lien ?", RUSES_LIEN[bon],
                     [RUSES_LIEN[k] for k in autres[:2]], EXPLICATIONS_LIEN[bon], "lien")


def question_domaine(domains):
    """« Ce lien mene-t-il au site de la marque ? » / « Quel est le vrai domaine ? »"""
    for domain in domains or []:
        d = domain.lower().strip(".")
        if d.startswith("www."):
            d = d[4:]
        if not d or is_ip_literal(d):
            continue
        reg = registrable_domain(d)
        brand, _ = check_typosquatting(d)
        if brand:
            officiel = KNOWN_BRANDS[brand][0]
            nom = _nom_marque(brand)
            return _question(
                f"Ce lien mène-t-il au site de {nom} ?",
                f"Non : il mène à {reg}",
                [f"Oui, au site officiel {officiel}", f"Oui, puisque l'adresse contient « {brand} »"],
                f"Le vrai domaine se lit à la fin de l'adresse, juste avant le premier « / » : ici {reg}. "
                f"Le site de {nom} est {officiel}.",
                "domaine",
            )
        labels = d.split(".")
        if len(labels) - len(reg.split(".")) >= 2:
            # a.b.c.d : vrai domaine c.d ; fausses pistes a.b et b.c
            return _question(
                f"Quel est le vrai domaine de « {_court(d, 60)} » ?",
                reg, [".".join(labels[0:2]), ".".join(labels[1:3])],
                f"Le vrai domaine se lit à la fin, juste avant le premier « / » : {reg}. Tout ce qui précède est "
                "choisi librement par le propriétaire du site, escroc compris.",
                "domaine",
            )
    return None


# ---------------------------------------------------------------------------
# Questions sur un message
# ---------------------------------------------------------------------------
def question_ruse_message(indicators):
    cles = [i["key"] for i in indicators if i["key"] in RUSES]
    if not cles:
        return None
    bon = cles[0]
    autres = [k for k in RUSES if k not in cles and k != "fake_operator_number"]
    _rng.shuffle(autres)
    why = next(i["why"] for i in indicators if i["key"] == bon)
    return _question("Quelle ruse ce message utilise-t-il ?", RUSES[bon],
                     [RUSES[k] for k in autres[:2]], why, "ruse")


def _phrases_neutres(segments):
    """Phrases du message qui ne contiennent AUCUN passage surligne : fausses
    pistes plausibles, tirees du message lui-meme."""
    texte, marques, pos = "", [], 0
    for s in segments or []:
        if s.get("k"):
            marques.append((pos, pos + len(s["t"])))
        texte += s["t"]
        pos += len(s["t"])
    morceaux = []
    for m in re.finditer(r"[^.!?\n:;,()«»\"]+", texte):
        if any(m.start() < e and s < m.end() for s, e in marques):
            continue
        phrase = re.sub(r"\s+", " ", m.group()).strip(" -–—'’")
        mots = phrase.split()
        if len(mots) < 3 or re.search(r"https?://|www\.|\d{4,}", phrase):
            continue
        morceaux.append(" ".join(mots[:8]))
    return list(dict.fromkeys(morceaux))


def question_passage(indicators, segments):
    graves = [i for i in indicators if i["key"] not in ("ml", "greeting") and i.get("excerpts")]
    if not graves:
        return None
    ind = graves[0]
    bonne = _court(max(ind["excerpts"], key=len))
    neutres = [p for p in _phrases_neutres(segments) if p.lower() not in bonne.lower()]
    if len(neutres) < 2:
        return None
    _rng.shuffle(neutres)
    return _question("Quel passage aurait dû t'alerter le plus ?", f"« {bonne} »",
                     [f"« {_court(p)} »" for p in neutres[:2]],
                     f"« {bonne} » : {ind['why']}", "passage")


def question_reflexe(cles, eviter=None):
    """Le bon reflexe face a l'indice principal (de preference un autre que
    celui de la question sur la ruse)."""
    pool = [k for k in dict.fromkeys(REFLEXE_DE.get(k, k) for k in cles) if k in REFLEXES and k != "_defaut"]
    choix = next((k for k in pool if k != eviter), pool[0] if pool else "_defaut")
    q, bonne, mauvaises, expl = REFLEXES[choix]
    return _question(q, bonne, mauvaises, expl, "reflexe")


def construire_quiz(result):
    """2 ou 3 questions pour une analyse classee PHISHING, ou [] sinon."""
    if result.get("label") != "PHISHING":
        return []
    questions = []
    indicators = result.get("indicators")
    domaine = question_domaine(result.get("domains"))
    if indicators is None:  # lien seul
        questions += [question_ruse_lien(result.get("reasons", []), sans_marque=bool(domaine)), domaine]
        cles, eviter = ["link"], None
    else:
        cles = [i["key"] for i in indicators]
        ruse = question_ruse_message(indicators)
        questions += [ruse, domaine or question_passage(indicators, result.get("segments"))]
        eviter = next((k for k in cles if k in RUSES), None) if ruse else None
    questions = [q for q in questions if q]
    questions.append(question_reflexe(cles, eviter))
    return questions[:3] if len(questions) >= 2 else []


# ---------------------------------------------------------------------------
# Jeton chiffre et enregistrement des reponses
# ---------------------------------------------------------------------------
def init_quiz_tables(conn):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS quiz_reponses (
            id SERIAL PRIMARY KEY,
            user_id INTEGER NOT NULL,
            jeton TEXT NOT NULL,
            analysis_id INTEGER,
            question INTEGER NOT NULL,
            correcte BOOLEAN NOT NULL,
            created_at TEXT,
            UNIQUE(jeton, question)
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS quiz_reponses_user ON quiz_reponses(user_id)")


def emettre_quiz(result, user_id, analysis_id, fernet):
    """Questions pour le navigateur (sans les reponses) + jeton chiffre."""
    questions = construire_quiz(result)
    if not questions or not user_id:
        return None
    secret = {"u": user_id, "a": analysis_id,
              "r": [[q["bonne"], q["explication"]] for q in questions],
              "n": _rng.getrandbits(48)}
    jeton = fernet.encrypt(json.dumps(secret, ensure_ascii=False).encode()).decode()
    return {"jeton": jeton, "questions": [{"q": q["q"], "options": q["options"], "kind": q["kind"]} for q in questions]}


def register_quiz(app, *, get_db, resolve_user_id, fernet, rate_limit):
    @app.route("/api/quiz/reponse", methods=["POST"])
    @rate_limit
    def api_quiz_reponse():
        user_id = resolve_user_id()
        if not user_id:
            return jsonify({"error": "connexion requise"}), 401
        data = request.get_json(silent=True) or {}
        jeton = data.get("jeton")
        try:
            question = int(data.get("question"))
            choix = int(data.get("choix"))
            secret = json.loads(fernet.decrypt(str(jeton).encode(), ttl=DUREE_JETON_SECONDES))
        except (TypeError, ValueError, InvalidToken):
            return jsonify({"error": "quiz expiré ou invalide"}), 400
        if secret.get("u") != user_id:
            return jsonify({"error": "quiz expiré ou invalide"}), 400
        reponses = secret.get("r") or []
        if not 0 <= question < len(reponses):
            return jsonify({"error": "question inconnue"}), 400
        bonne, explication = reponses[question]
        correcte = choix == bonne

        empreinte = hashlib.sha256(str(jeton).encode()).hexdigest()
        conn = get_db()
        try:
            # Seule la premiere reponse a chaque question compte.
            conn.execute("""
                INSERT INTO quiz_reponses (user_id, jeton, analysis_id, question, correcte, created_at)
                VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT (jeton, question) DO NOTHING
            """, (user_id, empreinte, secret.get("a"), question, correcte, _now()))
            conn.commit()
        finally:
            conn.close()
        return jsonify({"correcte": correcte, "bonne": bonne, "explication": explication})

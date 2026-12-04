"""
Signalement communautaire et liste noire locale FishGuard.

Un utilisateur connecte signale un LIEN, un NUMERO de telephone ou un MESSAGE
(SMS, WhatsApp...) qu'il juge frauduleux. Chaque signalement alimente une
fiche de la liste noire ; les analyses (/api/analyze : messages, liens, QR
codes, extension, application mobile) consultent ensuite cette liste.

Garde-fous contre les abus :
- il faut un compte (session ou cle API personnelle) ; une personne = une
  voix par fiche, quel que soit le nombre de fois ou elle signale ;
- une fiche ne pese sur les analyses qu'une fois CONFIRMEE : par
  SEUIL_CONFIRMATION comptes differents, ou par un administrateur ;
- un administrateur peut rejeter une fiche (faux signalement, numero
  officiel...) : elle ne sera plus jamais confirmee automatiquement ;
- les numeros courts (services officiels des operateurs) et les grands
  domaines connus (google.com, tmoney.tg...) ne peuvent pas etre mis en liste
  noire en bloc : pour ces derniers, seule l'adresse exacte est retenue ;
- debit limite par compte (voir app.py, REPORT_LIMITER).

Donnees personnelles : on ne conserve ni le texte complet d'un message
signale, ni commentaire libre. Un message est reduit a une empreinte (hachage
du texte normalise, chiffres retires) et a un court extrait dont tous les
chiffres sont masques, utile a la moderation. Les numeros sont masques sur
les pages publiques. Une fiche sans nouveau signalement depuis
DUREE_VALIDITE_JOURS ne compte plus (les numeros sont reattribues).
"""
import hashlib
import re
import unicodedata
from datetime import datetime, timedelta
from urllib.parse import urlparse

from flask import abort, jsonify, redirect, render_template, request, session, url_for

from urlintel import extract_urls, is_allowlisted_domain, URL_SHORTENERS

SEUIL_CONFIRMATION = 3
DUREE_VALIDITE_JOURS = 365
MESSAGE_MIN_CARACTERES = 40
APERCU_MAX = 160

TYPES = {"lien": "Lien", "numero": "Numéro", "message": "Message"}
STATUTS = {"en_attente": "En attente", "confirme": "Confirmé", "rejete": "Rejeté"}
CATEGORIES = {
    "mobile_money": "Mobile Money (Flooz, TMoney, MoMo…)",
    "faux_transfert": "Faux transfert « envoyé par erreur »",
    "fausse_admin": "Fausse administration ou faux service client",
    "faux_gain": "Faux gain, faux sondage, faux concours",
    "emploi": "Fausse offre d'emploi",
    "faux_site": "Faux site de banque, d'opérateur ou de livraison",
    "autre": "Autre arnaque",
}

# Numero de telephone dans un texte : 8 chiffres ou plus, separes ou non par
# des espaces, points ou tirets, avec indicatif eventuel.
NUMERO_DANS_TEXTE = re.compile(r"(?<![\w+])(?:\+|00)?\d[\d .-]{6,16}\d(?!\w)")


def _now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


# =============================================================================
# Normalisation : deux saisies differentes du meme lien ou du meme numero
# doivent tomber sur la meme fiche.
# =============================================================================
def normaliser_lien(brut):
    """Renvoie (valeur, affichage) ou None.

    Valeur = nom de domaine (sans www.). Pour un raccourcisseur (bit.ly...) ou
    un grand domaine de confiance (docs.google.com, facebook.com...), on garde
    domaine + chemin : signaler un faux formulaire Google ne doit pas mettre
    tout google.com en liste noire."""
    brut = (brut or "").strip()
    if not brut or len(brut) > 2000:
        return None
    if not re.match(r"^[a-z][a-z0-9+.-]*://", brut, re.I):
        brut = "http://" + brut
    try:
        parsed = urlparse(brut)
    except ValueError:
        return None
    if parsed.scheme.lower() not in ("http", "https"):
        return None
    host = (parsed.hostname or "").strip(".").lower()
    if host.startswith("www."):
        host = host[4:]
    if "." not in host or not re.fullmatch(r"[a-z0-9.-]+", host) or len(host) > 253:
        return None
    partage = host in URL_SHORTENERS or is_allowlisted_domain(host)
    if partage:
        chemin = re.sub(r"/+$", "", parsed.path or "")
        if not chemin:
            return None  # "google.com" tout court : jamais en liste noire
        valeur = host + chemin
    else:
        valeur = host
    return valeur, valeur


def normaliser_numero(brut, mobile_seulement=False):
    """Renvoie (valeur, affichage) ou None. Valeur au format +<indicatif><numero>.

    Un numero togolais saisi sur 8 chiffres (90 12 34 56) devient +22890123456.
    Les numeros de moins de 8 chiffres (numeros courts des operateurs et
    services officiels) sont refuses. mobile_seulement : pour un numero
    trouve DANS un message, on n'accepte que les portables togolais (7x, 9x)
    ou un numero ecrit avec son indicatif, pour ne pas prendre un montant
    ("10 000 000 F") pour un numero."""
    brut = (brut or "").strip()
    if not brut or len(brut) > 30 or re.search(r"[^\d\s.+()-]", brut):
        return None
    chiffres = re.sub(r"\D", "", brut)
    international = brut.startswith("+") or chiffres.startswith("00")
    if chiffres.startswith("00"):
        chiffres = chiffres[2:]
    if not international:
        if len(chiffres) == 8 and chiffres[0] in ("79" if mobile_seulement else "279"):
            chiffres = "228" + chiffres
        elif not (chiffres.startswith("228") and len(chiffres) == 11):
            return None
    if not 8 <= len(chiffres) <= 15:
        return None
    if chiffres.startswith("228") and len(chiffres) != 11:
        return None
    valeur = "+" + chiffres
    return valeur, formater_numero(valeur)


def formater_numero(valeur):
    if valeur.startswith("+228") and len(valeur) == 12:
        n = valeur[4:]
        return f"+228 {n[0:2]} {n[2:4]} {n[4:6]} {n[6:8]}"
    return valeur


def masquer_numero(valeur):
    """'+22890123456' -> '+228 90 •• •• 56' (pages publiques)."""
    if valeur.startswith("+228") and len(valeur) == 12:
        n = valeur[4:]
        return f"+228 {n[0:2]} •• •• {n[6:8]}"
    return valeur[:4] + " •• •• " + valeur[-2:]


def _texte_normalise(texte):
    t = unicodedata.normalize("NFD", texte.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return t


def empreinte_message(texte):
    """Renvoie (empreinte, apercu) ou None.

    L'empreinte ignore la casse, les accents, la ponctuation, les chiffres et
    les liens : la meme campagne d'arnaque envoyee avec un autre numero ou un
    autre lien garde la meme empreinte. L'apercu masque tous les chiffres
    (montants, numeros, codes) avant d'etre conserve."""
    texte = (texte or "").strip()
    t = _texte_normalise(texte)
    t = re.sub(r"https?://\S+|www\.\S+", " ", t)
    t = re.sub(r"[^a-z]+", " ", t).strip()
    if len(t) < MESSAGE_MIN_CARACTERES:
        return None
    empreinte = hashlib.sha256(t.encode()).hexdigest()
    apercu = re.sub(r"\d", "•", re.sub(r"\s+", " ", texte))
    if len(apercu) > APERCU_MAX:
        apercu = apercu[:APERCU_MAX - 1].rstrip() + "…"
    return empreinte, apercu


def elements_du_message(texte):
    """Liens et numeros contenus dans un message : [(type, valeur, affichage, extrait)]."""
    vus, out = set(), []
    for url in extract_urls(texte or ""):
        norm = normaliser_lien(url)
        if norm and ("lien", norm[0]) not in vus:
            vus.add(("lien", norm[0]))
            brut = url[7:] if url.startswith("http://") and url[7:] in texte else url
            out.append(("lien", norm[0], norm[1], brut))
    for m in NUMERO_DANS_TEXTE.finditer(texte or ""):
        norm = normaliser_numero(m.group(0), mobile_seulement=True)
        if norm and ("numero", norm[0]) not in vus:
            vus.add(("numero", norm[0]))
            out.append(("numero", norm[0], norm[1], m.group(0)))
    return out


def normaliser(type_, brut):
    if type_ == "lien":
        return normaliser_lien(brut)
    if type_ == "numero":
        return normaliser_numero(brut)
    if type_ == "message":
        return empreinte_message(brut)
    return None


def affichage_public(fiche, admin=False):
    """Ce qu'on montre d'une fiche : numero masque, lien non cliquable."""
    if fiche["kind"] == "numero":
        return formater_numero(fiche["value"]) if admin else masquer_numero(fiche["value"])
    if fiche["kind"] == "lien":
        return fiche["display"].replace(".", "[.]") if not admin else fiche["display"]
    return fiche["display"]


# =============================================================================
# Base de donnees
# =============================================================================
def init_report_tables(conn):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS blacklist_entries (
            id SERIAL PRIMARY KEY,
            kind TEXT NOT NULL,
            value TEXT NOT NULL,
            display TEXT NOT NULL,
            category TEXT,
            status TEXT NOT NULL DEFAULT 'en_attente',
            decided_by TEXT,
            created_at TEXT,
            last_report_at TEXT,
            decided_at TEXT,
            UNIQUE(kind, value)
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS blacklist_reports (
            id SERIAL PRIMARY KEY,
            entry_id INTEGER NOT NULL REFERENCES blacklist_entries(id) ON DELETE CASCADE,
            user_id INTEGER NOT NULL,
            category TEXT,
            source TEXT,
            created_at TEXT,
            UNIQUE(entry_id, user_id)
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS blacklist_reports_user ON blacklist_reports(user_id)")


def _nb_signalements(conn, entry_id):
    return conn.execute(
        "SELECT COUNT(*) c FROM blacklist_reports WHERE entry_id = ?", (entry_id,)).fetchone()["c"]


def _enregistrer(conn, user_id, type_, valeur, affichage, categorie, source):
    """Ajoute la voix de ce compte a la fiche (creee au besoin). Renvoie un resume."""
    now = _now()
    fiche = conn.execute(
        "INSERT INTO blacklist_entries (kind, value, display, category, created_at, last_report_at) "
        "VALUES (?, ?, ?, ?, ?, ?) "
        "ON CONFLICT(kind, value) DO UPDATE SET kind = EXCLUDED.kind "
        "RETURNING id, status",
        (type_, valeur, affichage, categorie, now, now)).fetchone()
    nouveau = conn.execute(
        "INSERT INTO blacklist_reports (entry_id, user_id, category, source, created_at) "
        "VALUES (?, ?, ?, ?, ?) ON CONFLICT(entry_id, user_id) DO NOTHING RETURNING id",
        (fiche["id"], user_id, categorie, source, now)).fetchone()
    if nouveau is not None:
        # Seule une NOUVELLE voix prolonge la validite de la fiche.
        conn.execute("UPDATE blacklist_entries SET last_report_at = ? WHERE id = ?", (now, fiche["id"]))
    nb = _nb_signalements(conn, fiche["id"])
    statut = fiche["status"]
    if statut == "en_attente" and nb >= SEUIL_CONFIRMATION:
        statut = "confirme"
        conn.execute(
            "UPDATE blacklist_entries SET status = 'confirme', decided_by = 'communaute', decided_at = ? "
            "WHERE id = ?", (now, fiche["id"]))
    # La categorie la plus citee devient celle de la fiche.
    top = conn.execute(
        "SELECT category FROM blacklist_reports WHERE entry_id = ? AND category IS NOT NULL "
        "GROUP BY category ORDER BY COUNT(*) DESC, MIN(id) LIMIT 1", (fiche["id"],)).fetchone()
    if top:
        conn.execute("UPDATE blacklist_entries SET category = ? WHERE id = ?", (top["category"], fiche["id"]))
    return {
        "type": type_,
        "affichage": masquer_numero(valeur) if type_ == "numero" else affichage,
        "signalements": nb,
        "seuil": SEUIL_CONFIRMATION,
        # Une fiche rejetee par la moderation apparait "en attente" au
        # signaleur : on ne lui apprend pas comment contourner la moderation.
        "statut": "confirme" if statut == "confirme" else "en_attente",
        "deja_signale": nouveau is None,
    }


def signaler(conn, user_id, type_, brut, categorie=None, source="web"):
    """Enregistre un signalement. Leve ValueError si la saisie est invalide.

    Un message signale ajoute aussi une voix a chaque lien et numero qu'il
    contient : c'est ce qui permet de reconnaitre la meme arnaque envoyee
    avec un texte different."""
    if type_ not in TYPES:
        raise ValueError("type de signalement inconnu")
    if categorie not in CATEGORIES:
        categorie = None
    norm = normaliser(type_, brut)
    elements = []
    if type_ == "message":
        elements = elements_du_message(brut)
        if not norm and not elements:
            raise ValueError("message trop court : colle le message complet")
    elif not norm:
        raise ValueError("lien invalide ou trop général" if type_ == "lien"
                         else "numéro invalide (8 chiffres au moins, numéros courts exclus)")
    resultats = []
    if norm:
        resultats.append(_enregistrer(conn, user_id, type_, norm[0], norm[1], categorie, source))
    for t, valeur, affichage, _ in elements:
        resultats.append(_enregistrer(conn, user_id, t, valeur, affichage, categorie, source))
    conn.commit()
    return resultats


def rechercher(conn, texte, expediteur=None, lien_seul=False):
    """Fiches CONFIRMEES (et encore valides) qui correspondent a ce texte.

    Renvoie [{type, affichage, signalements, extraits}] : les extraits sont les
    passages du texte a surligner."""
    candidats = {}
    if lien_seul:
        norm = normaliser_lien(texte)
        if norm:
            candidats[("lien", norm[0])] = [texte.strip()]
    else:
        for t, valeur, _, extrait in elements_du_message(texte):
            candidats.setdefault((t, valeur), []).append(extrait)
        norm = empreinte_message(texte)
        if norm:
            candidats[("message", norm[0])] = []
    if expediteur:
        norm = normaliser_numero(expediteur)
        if norm:
            candidats.setdefault(("numero", norm[0]), [])
    if not candidats:
        return []
    # Un lien est aussi reconnu par son domaine seul (fiche "domaine entier").
    for (t, valeur), extraits in list(candidats.items()):
        if t == "lien" and "/" in valeur:
            candidats.setdefault(("lien", valeur.split("/", 1)[0]), extraits)

    limite = (datetime.now() - timedelta(days=DUREE_VALIDITE_JOURS)).strftime("%Y-%m-%d %H:%M:%S")
    conditions = " OR ".join(["(e.kind = ? AND e.value = ?)"] * len(candidats))
    params = [x for cle in candidats for x in cle]
    rows = conn.execute(f"""
        SELECT e.id, e.kind, e.value, e.display, e.category,
               (SELECT COUNT(*) FROM blacklist_reports r WHERE r.entry_id = e.id) AS nb
        FROM blacklist_entries e
        WHERE e.status = 'confirme' AND e.last_report_at >= ? AND ({conditions})
    """, [limite] + params).fetchall()
    out = []
    for r in rows:
        out.append({
            "type": r["kind"],
            "affichage": masquer_numero(r["value"]) if r["kind"] == "numero" else r["display"],
            "categorie": CATEGORIES.get(r["category"]),
            "signalements": r["nb"],
            "extraits": candidats.get((r["kind"], r["value"]), []),
        })
    return out


def raison_communaute(correspondances):
    """Phrase ajoutee aux raisons d'une analyse."""
    parts = []
    for c in correspondances:
        quoi = {"lien": "Lien", "numero": "Numéro", "message": "Message"}[c["type"]]
        cible = f" {c['affichage']}" if c["type"] != "message" else ""
        n = c["signalements"]
        parts.append(f"{quoi}{cible} en liste noire FishGuard ({n} signalement{'s' if n > 1 else ''})")
    return "Signalé par la communauté : " + " ; ".join(parts)


def statistiques(conn):
    row = conn.execute("""
        SELECT
          (SELECT COUNT(*) FROM blacklist_reports) AS signalements,
          (SELECT COUNT(*) FROM blacklist_entries WHERE status = 'confirme') AS confirmes,
          (SELECT COUNT(*) FROM blacklist_entries WHERE status = 'en_attente') AS en_attente,
          (SELECT COUNT(DISTINCT user_id) FROM blacklist_reports) AS contributeurs
    """).fetchone()
    return dict(row)


# =============================================================================
# Routes
# =============================================================================
def register_reports(app, *, get_db, login_required, resolve_user_id, is_admin, rate_limit):
    """Branche le signalement communautaire sur l'application Flask.

    resolve_user_id : compte courant (session ou cle API personnelle) ou None.
    rate_limit : decorateur de limitation de debit (par compte)."""

    def fiches(conn, statut, limite=50, admin=False):
        rows = conn.execute(f"""
            SELECT e.*, (SELECT COUNT(*) FROM blacklist_reports r WHERE r.entry_id = e.id) AS nb
            FROM blacklist_entries e WHERE e.status = ?
            ORDER BY e.last_report_at DESC LIMIT {int(limite)}
        """, (statut,)).fetchall()
        return [dict(r, public=affichage_public(r, admin=admin), categorie_label=CATEGORIES.get(r["category"]))
                for r in rows]

    @app.route("/signaler")
    def report_page():
        conn = get_db()
        try:
            stats = statistiques(conn)
            confirmees = fiches(conn, "confirme", limite=12)
            mes = []
            if "user_id" in session:
                mes = [dict(r, public=affichage_public(r)) for r in conn.execute("""
                    SELECT e.kind, e.value, e.display, e.status, r.created_at,
                           (SELECT COUNT(*) FROM blacklist_reports x WHERE x.entry_id = e.id) AS nb
                    FROM blacklist_reports r JOIN blacklist_entries e ON e.id = r.entry_id
                    WHERE r.user_id = ? ORDER BY r.id DESC LIMIT 20
                """, (session["user_id"],)).fetchall()]
        finally:
            conn.close()
        for m in mes:
            if m["status"] == "rejete":
                m["status"] = "en_attente"
        return render_template(
            "signaler.html", user_name=session.get("user_name"), logged_in="user_id" in session,
            stats=stats, confirmees=confirmees, mes=mes, categories=CATEGORIES, types=TYPES,
            statuts=STATUTS, seuil=SEUIL_CONFIRMATION, admin="user_id" in session and is_admin(),
            prefill_type=request.args.get("type", ""), prefill=request.args.get("valeur", "")[:2000])

    @app.route("/api/signalements", methods=["POST"])
    @rate_limit
    def api_report():
        user_id = resolve_user_id()
        if user_id is None:
            return jsonify({"error": "connecte-toi pour signaler une arnaque"}), 401
        data = request.get_json(silent=True) or {}
        type_ = data.get("type")
        valeur = data.get("valeur")
        if not isinstance(valeur, str) or not valeur.strip():
            return jsonify({"error": "rien à signaler"}), 400
        if len(valeur) > 5000:
            return jsonify({"error": "texte trop long (5000 caractères au plus)"}), 400
        source = data.get("source") if data.get("source") in ("web", "extension", "mobile") else "web"
        conn = get_db()
        try:
            resultats = signaler(conn, user_id, type_, valeur, data.get("categorie"), source)
        except ValueError as e:
            return jsonify({"error": str(e)}), 400
        finally:
            conn.close()
        return jsonify({"ok": True, "fiches": resultats})

    @app.route("/api/liste-noire")
    def api_blacklist():
        """Liste noire confirmee, pour l'application mobile (blocage d'appels)
        et l'extension. Reservee aux comptes (session ou cle API)."""
        if resolve_user_id() is None:
            return jsonify({"error": "authentification requise (session ou cle API)"}), 401
        type_ = request.args.get("type")
        limite = (datetime.now() - timedelta(days=DUREE_VALIDITE_JOURS)).strftime("%Y-%m-%d %H:%M:%S")
        conn = get_db()
        try:
            sql = ("SELECT e.kind, e.value, e.category, e.last_report_at, "
                   "(SELECT COUNT(*) FROM blacklist_reports r WHERE r.entry_id = e.id) AS nb "
                   "FROM blacklist_entries e "
                   "WHERE e.status = 'confirme' AND e.kind IN ('lien', 'numero') AND e.last_report_at >= ?")
            params = [limite]
            if type_ in ("lien", "numero"):
                sql += " AND e.kind = ?"
                params.append(type_)
            rows = conn.execute(sql + " ORDER BY e.last_report_at DESC LIMIT 5000", params).fetchall()
        finally:
            conn.close()
        return jsonify({"genere_le": _now(), "elements": [
            {"type": r["kind"], "valeur": r["value"], "categorie": r["category"],
             "categorie_label": CATEGORIES.get(r["category"]), "signalements": r["nb"],
             "dernier_signalement": r["last_report_at"]}
            for r in rows]})

    @app.route("/api/signalements/mine")
    def api_my_reports():
        """Signalements du compte courant (session ou cle API), pour l'appli
        mobile. Une fiche rejetee reste affichee "en attente", comme sur le site."""
        user_id = resolve_user_id()
        if user_id is None:
            return jsonify({"error": "authentification requise (session ou cle API)"}), 401
        conn = get_db()
        try:
            rows = conn.execute("""
                SELECT e.kind, e.value, e.display, e.status, e.category, r.created_at,
                       (SELECT COUNT(*) FROM blacklist_reports x WHERE x.entry_id = e.id) AS nb
                FROM blacklist_reports r JOIN blacklist_entries e ON e.id = r.entry_id
                WHERE r.user_id = ? ORDER BY r.id DESC LIMIT 50
            """, (user_id,)).fetchall()
        finally:
            conn.close()
        return jsonify({"seuil": SEUIL_CONFIRMATION, "elements": [{
            "type": r["kind"],
            "affichage": formater_numero(r["value"]) if r["kind"] == "numero" else r["display"],
            "statut": "confirme" if r["status"] == "confirme" else "en_attente",
            "categorie": r["category"],
            "categorie_label": CATEGORIES.get(r["category"]),
            "signalements": r["nb"],
            "date": r["created_at"],
        } for r in rows]})

    @app.route("/admin/signalements")
    @login_required
    def admin_reports():
        if not is_admin():
            abort(404)
        onglet = request.args.get("onglet", "en_attente")
        if onglet not in STATUTS:
            onglet = "en_attente"
        conn = get_db()
        try:
            stats = statistiques(conn)
            liste = fiches(conn, onglet, limite=200, admin=True)
        finally:
            conn.close()
        return render_template("admin_signalements.html", user_name=session.get("user_name"),
                               stats=stats, fiches=liste, onglet=onglet, statuts=STATUTS, types=TYPES,
                               seuil=SEUIL_CONFIRMATION)

    @app.route("/admin/signalements/<int:entry_id>/<action>", methods=["POST"])
    @login_required
    def admin_report_decide(entry_id, action):
        if not is_admin():
            abort(404)
        statut = {"confirmer": "confirme", "rejeter": "rejete", "reouvrir": "en_attente"}.get(action)
        if not statut:
            abort(404)
        conn = get_db()
        try:
            conn.execute(
                "UPDATE blacklist_entries SET status = ?, decided_by = 'moderation', decided_at = ? WHERE id = ?",
                (statut, _now(), entry_id))
            conn.commit()
        finally:
            conn.close()
        return redirect(url_for("admin_reports", onglet=request.form.get("onglet", "en_attente")))

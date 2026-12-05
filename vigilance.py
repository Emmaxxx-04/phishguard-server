"""
Score de vigilance : des points gagnes en apprenant a reperer les arnaques.

Sources (aucune nouvelle donnee collectee, tout vient de tables existantes) :
- mini-quiz apres un verdict « arnaque » (quiz_reponses, voir quiz.py) :
  POINTS_BONNE par bonne reponse, POINTS_PARTICIPATION sinon, plafonne a
  PLAFOND_QUIZ_JOUR par jour pour qu'on ne puisse pas « farmer » en analysant
  le meme message en boucle ;
- signalements communautaires (blacklist_reports, voir signalements.py) :
  POINTS_SIGNALEMENT par signalement (PLAFOND_SIGNALEMENTS_JOUR par jour),
  plus POINTS_CONFIRME quand la fiche est confirmee par d'autres personnes
  ou par la moderation (le signalement etait juste).

Particuliers : leur score seul, sans classement. Espace Entreprise : points
de chaque membre depuis son arrivee et classement par equipe (moyenne des
points, pour que les petites equipes aient leur chance).
"""
from flask import abort, jsonify, redirect, request, session, url_for

POINTS_BONNE = 10
POINTS_PARTICIPATION = 2
PLAFOND_QUIZ_JOUR = 60
POINTS_SIGNALEMENT = 10
PLAFOND_SIGNALEMENTS_JOUR = 5
POINTS_CONFIRME = 20
EQUIPE_MAX = 40
SANS_EQUIPE = "Sans équipe"

NIVEAUX = [
    (0, "Débutant"),
    (50, "Attentif"),
    (200, "Vigilant"),
    (500, "Aguerri"),
    (1000, "Sentinelle"),
]


def niveau(points):
    """(nom, seuil du niveau, seuil du suivant ou None, progression 0-100)."""
    idx = max(i for i, (seuil, _) in enumerate(NIVEAUX) if points >= seuil)
    seuil, nom = NIVEAUX[idx]
    suivant = NIVEAUX[idx + 1] if idx + 1 < len(NIVEAUX) else None
    if not suivant:
        return {"nom": nom, "seuil": seuil, "suivant": None, "suivant_nom": None, "progression": 100}
    pct = int((points - seuil) * 100 / (suivant[0] - seuil))
    return {"nom": nom, "seuil": seuil, "suivant": suivant[0], "suivant_nom": suivant[1], "progression": pct}


def _compter(quiz_jours, sig_jours):
    """Points a partir des lignes par jour (quiz et signalements)."""
    pts_quiz, bonnes, total = 0, 0, 0
    for j in quiz_jours:
        b, t = int(j["bonnes"] or 0), int(j["total"] or 0)
        bonnes, total = bonnes + b, total + t
        pts_quiz += min(b * POINTS_BONNE + (t - b) * POINTS_PARTICIPATION, PLAFOND_QUIZ_JOUR)

    pts_sig, signalements, confirmes = 0, 0, 0
    for j in sig_jours:
        n, c = int(j["n"] or 0), int(j["confirmes"] or 0)
        signalements, confirmes = signalements + n, confirmes + c
        pts_sig += min(n, PLAFOND_SIGNALEMENTS_JOUR) * POINTS_SIGNALEMENT + c * POINTS_CONFIRME

    points = pts_quiz + pts_sig
    return {
        "points": points,
        "niveau": niveau(points),
        "quiz": {"bonnes": bonnes, "total": total, "points": pts_quiz,
                 "taux": round(bonnes * 100 / total) if total else None},
        "signalements": {"total": signalements, "confirmes": confirmes, "points": pts_sig},
    }


def score(conn, user_id, depuis=None):
    """Points de vigilance d'un compte (depuis une date « AAAA-MM-JJ ... » si donnee)."""
    depuis = depuis or ""
    quiz_jours = conn.execute("""
        SELECT substr(created_at, 1, 10) AS jour,
               SUM(CASE WHEN correcte THEN 1 ELSE 0 END) AS bonnes, COUNT(*) AS total
        FROM quiz_reponses WHERE user_id = ? AND created_at >= ? GROUP BY substr(created_at, 1, 10)
    """, (user_id, depuis)).fetchall()
    sig_jours = conn.execute("""
        SELECT substr(r.created_at, 1, 10) AS jour, COUNT(*) AS n,
               SUM(CASE WHEN e.status = 'confirme' THEN 1 ELSE 0 END) AS confirmes
        FROM blacklist_reports r JOIN blacklist_entries e ON e.id = r.entry_id
        WHERE r.user_id = ? AND r.created_at >= ? GROUP BY substr(r.created_at, 1, 10)
    """, (user_id, depuis)).fetchall()
    return _compter(quiz_jours, sig_jours)


def scores_organisation(conn, org_id):
    """Comme score(..., depuis=arrivee) pour chaque membre, en deux requetes
    au lieu de deux par membre (chaque requete coute un aller-retour vers la base)."""
    quiz, sig = {}, {}
    for r in conn.execute("""
        SELECT q.user_id, substr(q.created_at, 1, 10) AS jour,
               SUM(CASE WHEN q.correcte THEN 1 ELSE 0 END) AS bonnes, COUNT(*) AS total
        FROM quiz_reponses q JOIN org_members m ON m.user_id = q.user_id AND m.org_id = ?
        WHERE q.created_at >= COALESCE(m.joined_at, '')
        GROUP BY q.user_id, substr(q.created_at, 1, 10)
    """, (org_id,)).fetchall():
        quiz.setdefault(r["user_id"], []).append(r)
    for r in conn.execute("""
        SELECT r.user_id, substr(r.created_at, 1, 10) AS jour, COUNT(*) AS n,
               SUM(CASE WHEN e.status = 'confirme' THEN 1 ELSE 0 END) AS confirmes
        FROM blacklist_reports r JOIN blacklist_entries e ON e.id = r.entry_id
        JOIN org_members m ON m.user_id = r.user_id AND m.org_id = ?
        WHERE r.created_at >= COALESCE(m.joined_at, '')
        GROUP BY r.user_id, substr(r.created_at, 1, 10)
    """, (org_id,)).fetchall():
        sig.setdefault(r["user_id"], []).append(r)
    return lambda user_id: _compter(quiz.get(user_id, []), sig.get(user_id, []))


def classement_organisation(conn, org_id, membres=None):
    """Points de chaque membre (depuis son arrivee) et classement des equipes.
    `membres` : lignes deja chargees (id, email, display_name, joined_at, team)."""
    if membres is None:
        membres = conn.execute("""
            SELECT u.id, u.email, u.display_name, m.role, m.joined_at, m.team FROM org_members m
            JOIN users u ON u.id = m.user_id WHERE m.org_id = ?
        """, (org_id,)).fetchall()
    score_de = scores_organisation(conn, org_id)
    lignes = []
    for m in membres:
        s = score_de(m["id"])
        lignes.append({"id": m["id"], "nom": m["display_name"] or m["email"].split("@")[0],
                       "equipe": m["team"] or SANS_EQUIPE, "a_equipe": bool(m["team"]),
                       "points": s["points"], "niveau": s["niveau"]["nom"], "quiz_taux": s["quiz"]["taux"],
                       "signalements": s["signalements"]["total"]})
    lignes.sort(key=lambda x: (-x["points"], x["nom"].lower()))

    equipes = {}
    for l in lignes:
        e = equipes.setdefault(l["equipe"], {"nom": l["equipe"], "membres": 0, "total": 0,
                                             "sans_equipe": not l["a_equipe"]})
        e["membres"] += 1
        e["total"] += l["points"]
    for e in equipes.values():
        e["moyenne"] = round(e["total"] / e["membres"])
    rang = sorted(equipes.values(), key=lambda e: (e["sans_equipe"], -e["moyenne"], e["nom"].lower()))
    meilleure = max((e["moyenne"] for e in rang), default=0) or 1
    for e in rang:
        e["barre"] = round(e["moyenne"] * 100 / meilleure)
    return {"membres": lignes, "equipes": rang,
            "noms_equipes": sorted({l["equipe"] for l in lignes if l["a_equipe"]}, key=str.lower)}


def init_vigilance_tables(conn):
    cols = [r["column_name"] for r in conn.execute(
        "SELECT column_name FROM information_schema.columns WHERE table_name = 'org_members'").fetchall()]
    if "team" not in cols:
        conn.execute("ALTER TABLE org_members ADD COLUMN team TEXT")


def register_vigilance(app, *, get_db, login_required, resolve_user_id):
    @app.route("/api/vigilance")
    def api_vigilance():
        user_id = resolve_user_id()
        if not user_id:
            return jsonify({"error": "connexion requise"}), 401
        conn = get_db()
        try:
            return jsonify(score(conn, user_id))
        finally:
            conn.close()

    @app.route("/entreprise/<int:org_id>/membres/<int:user_id>/equipe", methods=["POST"])
    @login_required
    def org_set_team(org_id, user_id):
        equipe = " ".join(request.form.get("equipe", "").split())[:EQUIPE_MAX]
        conn = get_db()
        try:
            moi = conn.execute("SELECT role FROM org_members WHERE org_id = ? AND user_id = ?",
                               (org_id, session["user_id"])).fetchone()
            if not moi:
                abort(404)
            if moi["role"] not in ("owner", "admin"):
                abort(403)
            cur = conn.execute("UPDATE org_members SET team = ? WHERE org_id = ? AND user_id = ?",
                               (equipe or None, org_id, user_id))
            if not cur.rowcount:
                abort(404)
            conn.commit()
        finally:
            conn.close()
        return redirect(url_for("org_console", org_id=org_id, onglet="membres"))

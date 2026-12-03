"""
Pages juridiques et droits des personnes (loi togolaise n° 2019-014 du
29 octobre 2019 relative a la protection des donnees a caractere personnel).

- /conditions, /confidentialite, /mentions-legales : textes publics.
- /settings/mes-donnees/export : copie de ses donnees (droit d'acces).
- /settings/supprimer-compte : suppression du compte (droit d'effacement).
- purge_old_texts : le texte des messages analyses est efface apres
  RETENTION_DAYS jours ; seuls le verdict et les statistiques restent.

Les informations sur l'editeur (nom, adresse, RCCM...) se reglent par
variables d'environnement LEGAL_* : rien de personnel n'est ecrit en dur.
Tant qu'une valeur manque, la page affiche "[a completer]".
"""

import json
import os
from datetime import datetime, timedelta

from flask import Response, abort, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash

TERMS_VERSION = "2026-11-28"
RETENTION_DAYS = int(os.getenv("RETENTION_DAYS", "90"))
PURGED_TEXT = "[texte supprimé après la durée de conservation]"
MISSING = "[à compléter]"

_LEGAL_FIELDS = {
    "editor": "LEGAL_EDITOR_NAME",          # nom de l'entrepreneur ou raison sociale
    "status": "LEGAL_STATUS",               # ex. Entreprise individuelle, SARL...
    "address": "LEGAL_ADDRESS",
    "rccm": "LEGAL_RCCM",
    "nif": "LEGAL_NIF",
    "director": "LEGAL_DIRECTOR",           # directeur de la publication
    "email": "LEGAL_EMAIL",                 # adresse de contact publique
    "phone": "LEGAL_PHONE",
    "dpo_email": "LEGAL_DPO_EMAIL",         # contact donnees personnelles
    "ipdcp_ref": "LEGAL_IPDCP_REF",         # numero de recepisse / autorisation IPDCP
    "host": "LEGAL_HOST",                   # hebergeur de l'application
    "db_host": "LEGAL_DB_HOST",             # hebergeur de la base de donnees
    "hosting_region": "LEGAL_HOSTING_REGION",
    "tax_mention": "LEGAL_TAX_MENTION",     # ex. "hors taxes" ou "TVA non applicable"
}


def legal_info():
    info = {key: (os.getenv(env) or "").strip() or MISSING for key, env in _LEGAL_FIELDS.items()}
    if info["dpo_email"] == MISSING and info["email"] != MISSING:
        info["dpo_email"] = info["email"]
    return info


def init_legal_tables(conn):
    for column, kind in (("terms_accepted_at", "TEXT"), ("terms_version", "TEXT")):
        conn.execute(f"ALTER TABLE users ADD COLUMN IF NOT EXISTS {column} {kind}")


def record_terms_acceptance(conn, user_id):
    conn.execute("UPDATE users SET terms_accepted_at = ?, terms_version = ? WHERE id = ?",
                 (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), TERMS_VERSION, user_id))


def purge_old_texts(conn, days=None):
    """Efface le texte des analyses plus anciennes que la duree de
    conservation. Renvoie le nombre de lignes purgees."""
    cutoff = (datetime.now() - timedelta(days=days or RETENTION_DAYS)).strftime("%Y-%m-%d %H:%M:%S")
    cur = conn.execute(
        "UPDATE analyses SET text = ? WHERE timestamp < ? AND text IS DISTINCT FROM ?",
        (PURGED_TEXT, cutoff, PURGED_TEXT))
    conn.commit()
    return cur.rowcount


def export_user_data(conn, user_id):
    user = conn.execute(
        "SELECT id, email, display_name, created_at, terms_accepted_at, terms_version FROM users WHERE id = ?",
        (user_id,)).fetchone()
    analyses = conn.execute(
        "SELECT id, channel, sender, text, score, label, reasons, timestamp, corrected_label "
        "FROM analyses WHERE user_id = ? ORDER BY id", (user_id,)).fetchall()
    mailbox = conn.execute(
        "SELECT imap_host, imap_user, poll_seconds, created_at FROM mailbox_connections WHERE user_id = ?",
        (user_id,)).fetchall()
    reports = conn.execute(
        "SELECT sender, direction, timestamp FROM community_reports WHERE reported_by_user_id = ?",
        (user_id,)).fetchall()
    blacklist = conn.execute(
        "SELECT e.kind AS type, e.display AS element, r.category AS categorie, r.source, r.created_at "
        "FROM blacklist_reports r JOIN blacklist_entries e ON e.id = r.entry_id WHERE r.user_id = ? ORDER BY r.id",
        (user_id,)).fetchall()
    orgs = conn.execute(
        "SELECT o.id, o.name, o.plan, m.role, m.joined_at FROM org_members m "
        "JOIN organizations o ON o.id = m.org_id WHERE m.user_id = ?", (user_id,)).fetchall()
    api_keys = conn.execute(
        "SELECT name AS nom, key_prefix AS debut_de_cle, created_at, last_used_at, revoked_at "
        "FROM user_api_keys WHERE user_id = ? ORDER BY id", (user_id,)).fetchall()
    quiz = conn.execute(
        "SELECT analysis_id, question, correcte, created_at FROM quiz_reponses WHERE user_id = ? ORDER BY id",
        (user_id,)).fetchall()
    return {
        "export_genere_le": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "compte": dict(user) if user else None,
        "analyses": [dict(r) for r in analyses],
        "boites_mail_connectees": [dict(r) for r in mailbox],
        "signalements": [dict(r) for r in reports],
        "signalements_liste_noire": [dict(r) for r in blacklist],
        "organisations": [dict(r) for r in orgs],
        "cles_api": [dict(r) for r in api_keys],
        "reponses_quiz": [dict(r) for r in quiz],
        "note": "Le mot de passe, les cles API (seuls leurs 8 premiers caracteres sont conserves) et le mot de passe de boite mail ne sont pas exportes.",
    }


def blocking_organizations(conn, user_id):
    """Organisations dont l'utilisateur est proprietaire et qui ont d'autres
    membres : on ne les supprime pas a leur insu."""
    return conn.execute("""
        SELECT o.id, o.name FROM organizations o JOIN org_members m ON m.org_id = o.id
        WHERE m.user_id = ? AND m.role = 'owner'
          AND (SELECT COUNT(*) FROM org_members x WHERE x.org_id = o.id) > 1
    """, (user_id,)).fetchall()


def delete_user_account(conn, user_id):
    owned = [r["org_id"] for r in conn.execute(
        "SELECT org_id FROM org_members WHERE user_id = ? AND role = 'owner'", (user_id,)).fetchall()]
    for org_id in owned:
        conn.execute("DELETE FROM analyses WHERE org_id = ?", (org_id,))
        conn.execute("DELETE FROM organizations WHERE id = ?", (org_id,))
    for table, column in (("organizations", "created_by"), ("org_invitations", "created_by"),
                          ("org_api_keys", "created_by"), ("plan_requests", "requested_by")):
        conn.execute(f"UPDATE {table} SET {column} = NULL WHERE {column} = ?", (user_id,))
    conn.execute("DELETE FROM domain_sightings WHERE analysis_id IN (SELECT id FROM analyses WHERE user_id = ?)", (user_id,))
    conn.execute("DELETE FROM analyses WHERE user_id = ?", (user_id,))
    conn.execute("DELETE FROM community_reports WHERE reported_by_user_id = ?", (user_id,))
    conn.execute("DELETE FROM blacklist_reports WHERE user_id = ?", (user_id,))
    conn.execute("DELETE FROM quiz_reponses WHERE user_id = ?", (user_id,))
    conn.execute("DELETE FROM mailbox_connections WHERE user_id = ?", (user_id,))
    conn.execute("DELETE FROM email_tokens WHERE user_id = ?", (user_id,))
    conn.execute("DELETE FROM user_api_keys WHERE user_id = ?", (user_id,))
    conn.execute("DELETE FROM org_members WHERE user_id = ?", (user_id,))
    conn.execute("DELETE FROM users WHERE id = ?", (user_id,))
    conn.commit()


def register_legal(app, *, get_db, login_required, plans, format_price):
    def page(template, **extra):
        return render_template(template, legal=legal_info(), terms_version=TERMS_VERSION,
                               retention_days=RETENTION_DAYS, logged_in="user_id" in session,
                               **extra)

    @app.route("/conditions")
    def legal_terms():
        return page("legal_terms.html", plans=[plans[c] for c in ("corail", "silure", "caviar", "enterprise")],
                    format_price=format_price)

    @app.route("/confidentialite")
    def legal_privacy():
        return page("legal_privacy.html")

    @app.route("/mentions-legales")
    def legal_notice():
        return page("legal_notice.html")

    @app.route("/settings/mes-donnees/export")
    @login_required
    def export_my_data():
        conn = get_db()
        data = export_user_data(conn, session["user_id"])
        conn.close()
        body = json.dumps(data, ensure_ascii=False, indent=2, default=str)
        return Response(body, mimetype="application/json", headers={
            "Content-Disposition": "attachment; filename=fishguard-mes-donnees.json",
            "Cache-Control": "no-store",
        })

    @app.route("/settings/supprimer-compte", methods=["GET", "POST"])
    @login_required
    def delete_my_account():
        conn = get_db()
        blocking = blocking_organizations(conn, session["user_id"])
        if request.method == "GET":
            conn.close()
            return page("account_delete.html", blocking=blocking, error=None)
        user = conn.execute("SELECT password_hash FROM users WHERE id = ?", (session["user_id"],)).fetchone()
        if not user:
            conn.close()
            abort(404)
        if blocking:
            conn.close()
            return page("account_delete.html", blocking=blocking,
                        error="Retirez d'abord les autres membres de vos organisations."), 409
        if not check_password_hash(user["password_hash"], request.form.get("password", "")):
            conn.close()
            return page("account_delete.html", blocking=blocking, error="Mot de passe incorrect."), 403
        delete_user_account(conn, session["user_id"])
        conn.close()
        session.clear()
        return redirect(url_for("legal_account_deleted"))

    @app.route("/compte-supprime")
    def legal_account_deleted():
        return page("account_deleted.html")

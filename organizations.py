"""
Espace entreprise FishGuard (offre B2B).

Une ORGANISATION regroupe des membres (comptes FishGuard existants) et des
cles API d'organisation, sous un palier d'abonnement (voir plans.py).

Principes :
- meme application, memes comptes : un employe garde son compte FishGuard,
  rejoint l'organisation par invitation, et son extension/app le protege
  comme avant ;
- confidentialite des employes : la console montre des CHIFFRES (menaces
  bloquees, canaux, domaines malveillants, activite par membre), jamais le
  contenu des messages ou emails analyses ;
- les cles API d'organisation (prefixe "fgo_") sont stockees hachees et
  affichees une seule fois ; leur usage est compte et plafonne par palier ;
- l'abonnement payant (Silure, Caviar) se paie en ligne par Mobile Money ou
  carte via FedaPay (voir payments.py) ; Enterprise passe par une demande de
  devis traitee par l'equipe FishGuard.
"""
import hashlib
import re
import secrets
import threading
from datetime import datetime, timedelta

from flask import abort, jsonify, redirect, render_template, request, session, url_for

from plans import PLANS, PLAN_ORDER, DEFAULT_PLAN, get_plan, format_price, format_limit
from payments import (PERIODS, PaymentError, apply_if_paid, enforce_expiry, init_payment_tables)
from vigilance import classement_organisation

ORG_KEY_PREFIX = "fgo_"
ROLES = ("owner", "admin", "member")
ROLE_LABELS = {"owner": "Propriétaire", "admin": "Administrateur", "member": "Membre"}
INVITATION_DAYS = 7


def _now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _month():
    return datetime.now().strftime("%Y-%m")


def hash_secret(value):
    return hashlib.sha256(value.encode()).hexdigest()


# ---------------------------------------------------------------------------
# Schema
# ---------------------------------------------------------------------------
def init_org_tables(conn):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS organizations (
            id SERIAL PRIMARY KEY,
            name TEXT NOT NULL,
            plan TEXT NOT NULL DEFAULT 'corail',
            contact_phone TEXT,
            created_by INTEGER REFERENCES users(id),
            created_at TEXT
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS org_members (
            org_id INTEGER NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            role TEXT NOT NULL DEFAULT 'member',
            joined_at TEXT,
            PRIMARY KEY (org_id, user_id)
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS org_invitations (
            id SERIAL PRIMARY KEY,
            org_id INTEGER NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            email TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'member',
            token_hash TEXT UNIQUE NOT NULL,
            created_by INTEGER REFERENCES users(id),
            created_at TEXT,
            expires_at TEXT NOT NULL,
            accepted_at TEXT
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS org_api_keys (
            id SERIAL PRIMARY KEY,
            org_id INTEGER NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            name TEXT NOT NULL,
            key_prefix TEXT NOT NULL,
            key_hash TEXT UNIQUE NOT NULL,
            created_by INTEGER REFERENCES users(id),
            created_at TEXT,
            last_used_at TEXT,
            revoked_at TEXT
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS org_usage (
            org_id INTEGER NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            month TEXT NOT NULL,
            count INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY (org_id, month)
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS plan_requests (
            id SERIAL PRIMARY KEY,
            org_id INTEGER NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            requested_plan TEXT NOT NULL,
            requested_by INTEGER REFERENCES users(id),
            contact_phone TEXT,
            message TEXT,
            status TEXT NOT NULL DEFAULT 'pending',
            created_at TEXT,
            handled_at TEXT
        )
    """)
    cols = [r["column_name"] for r in conn.execute(
        "SELECT column_name FROM information_schema.columns WHERE table_name = 'analyses'"
    ).fetchall()]
    if "org_id" not in cols:
        conn.execute("ALTER TABLE analyses ADD COLUMN org_id INTEGER")
    init_payment_tables(conn)


# ---------------------------------------------------------------------------
# Acces aux donnees
# ---------------------------------------------------------------------------
def user_orgs(conn, user_id):
    return conn.execute("""
        SELECT o.*, m.role FROM organizations o
        JOIN org_members m ON m.org_id = o.id
        WHERE m.user_id = ? ORDER BY o.id
    """, (user_id,)).fetchall()


def membership(conn, org_id, user_id):
    return conn.execute(
        "SELECT * FROM org_members WHERE org_id = ? AND user_id = ?", (org_id, user_id)
    ).fetchone()


def count_members(conn, org_id):
    return conn.execute("SELECT COUNT(*) c FROM org_members WHERE org_id = ?", (org_id,)).fetchone()["c"]


def count_active_keys(conn, org_id):
    return conn.execute(
        "SELECT COUNT(*) c FROM org_api_keys WHERE org_id = ? AND revoked_at IS NULL", (org_id,)
    ).fetchone()["c"]


def month_usage(conn, org_id, month=None):
    row = conn.execute(
        "SELECT count FROM org_usage WHERE org_id = ? AND month = ?", (org_id, month or _month())
    ).fetchone()
    return row["count"] if row else 0


def resolve_org_key(conn, raw_key):
    """Retourne (org, key_row) pour une cle d'organisation valide, sinon (None, None)."""
    if not raw_key or not raw_key.startswith(ORG_KEY_PREFIX):
        return None, None
    key = conn.execute(
        "SELECT * FROM org_api_keys WHERE key_hash = ? AND revoked_at IS NULL", (hash_secret(raw_key),)
    ).fetchone()
    if not key:
        return None, None
    org = conn.execute("SELECT * FROM organizations WHERE id = ?", (key["org_id"],)).fetchone()
    return enforce_expiry(conn, org), key


def consume_quota(conn, org, key_id):
    """Compte une analyse pour l'organisation. Retourne (autorise, utilise, quota)."""
    quota = get_plan(org["plan"])["monthly_api_quota"]
    month = _month()
    row = conn.execute("""
        INSERT INTO org_usage (org_id, month, count) VALUES (?, ?, 1)
        ON CONFLICT (org_id, month) DO UPDATE SET count = org_usage.count + 1
        RETURNING count
    """, (org["id"], month)).fetchone()
    used = row["count"]
    if quota is not None and used > quota:
        conn.execute("UPDATE org_usage SET count = count - 1 WHERE org_id = ? AND month = ?", (org["id"], month))
        conn.commit()
        return False, used - 1, quota
    conn.execute("UPDATE org_api_keys SET last_used_at = ? WHERE id = ?", (_now(), key_id))
    conn.commit()
    return True, used, quota


def org_threat_stats(conn, org_id, days=30):
    """Statistiques agregees de l'organisation : analyses faites avec ses cles
    API + analyses de ses membres DEPUIS leur arrivee. Jamais de texte."""
    since = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")
    scope = """
        FROM analyses a
        WHERE a.timestamp >= ? AND (
            a.org_id = ?
            OR EXISTS (SELECT 1 FROM org_members m
                       WHERE m.org_id = ? AND m.user_id = a.user_id AND a.timestamp >= m.joined_at)
        )
    """
    params = (since, org_id, org_id)
    by_label = {r["label"]: r["n"] for r in conn.execute(
        f"SELECT a.label, COUNT(*) n {scope} GROUP BY a.label", params).fetchall()}
    by_channel = conn.execute(
        f"SELECT a.channel, COUNT(*) n, SUM(CASE WHEN a.label <> 'LEGITIME' THEN 1 ELSE 0 END) threats "
        f"{scope} GROUP BY a.channel ORDER BY threats DESC, n DESC", params).fetchall()
    per_member = conn.execute(f"""
        SELECT u.display_name, u.email, COUNT(a.id) n,
               SUM(CASE WHEN a.label <> 'LEGITIME' THEN 1 ELSE 0 END) threats
        {scope} AND a.user_id IS NOT NULL
        GROUP BY u.display_name, u.email ORDER BY threats DESC, n DESC
    """.replace("FROM analyses a", "FROM analyses a JOIN users u ON u.id = a.user_id"), params).fetchall()
    top_domains = conn.execute(f"""
        SELECT d.domain, COUNT(*) n FROM domain_sightings d
        WHERE d.analysis_id IN (SELECT a.id {scope} AND a.label <> 'LEGITIME')
        GROUP BY d.domain ORDER BY n DESC LIMIT 8
    """, params).fetchall()
    total = sum(by_label.values())
    threats = by_label.get("PHISHING", 0) + by_label.get("SUSPECT", 0)
    return {
        "days": days, "total": total, "threats": threats,
        "phishing": by_label.get("PHISHING", 0), "suspect": by_label.get("SUSPECT", 0),
        "by_channel": by_channel, "per_member": per_member, "top_domains": top_domains,
    }


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------
PAYABLE_PLANS = tuple(c for c in PLAN_ORDER if PLANS[c]["price_fcfa_month"])
PAYMENT_MESSAGES = {
    "approved": ("notice", "Paiement reçu, merci ! Votre palier est actif."),
    "pending": ("notice", "Paiement en cours de confirmation. Le palier s'activera dès que FedaPay le confirme (quelques minutes au plus)."),
    "declined": ("error", "Le paiement a été refusé (solde insuffisant ou opération non validée). Vous pouvez réessayer."),
    "canceled": ("error", "Paiement annulé. Aucun montant n'a été débité."),
    "amount_mismatch": ("error", "Le montant reçu ne correspond pas au palier : l'équipe FishGuard va vérifier et vous recontacter."),
}


def register_organizations(app, *, get_db, login_required, send_email, base_url, is_admin, limiter,
                           payment_provider=None):
    """Branche l'espace entreprise sur l'application Flask."""
    app.config["PAYMENT_PROVIDER"] = payment_provider

    def provider():
        return app.config.get("PAYMENT_PROVIDER")

    def load_org_for(org_id, min_role="member"):
        """Charge l'organisation si l'utilisateur connecte en est membre avec
        au moins le role demande. 404 sinon (on ne revele pas l'existence)."""
        conn = get_db()
        org = enforce_expiry(conn, conn.execute("SELECT * FROM organizations WHERE id = ?", (org_id,)).fetchone())
        member = membership(conn, org_id, session["user_id"]) if org else None
        if not org or not member:
            conn.close()
            abort(404)
        rank = {"member": 0, "admin": 1, "owner": 2}
        if rank[member["role"]] < rank[min_role]:
            conn.close()
            abort(403)
        return conn, org, member

    def render_console(conn, org, member, tab, **extra):
        plan = get_plan(org["plan"])
        members = conn.execute("""
            SELECT u.id, u.email, u.display_name, m.role, m.joined_at, m.team FROM org_members m
            JOIN users u ON u.id = m.user_id WHERE m.org_id = ?
            ORDER BY CASE m.role WHEN 'owner' THEN 0 WHEN 'admin' THEN 1 ELSE 2 END, m.joined_at
        """, (org["id"],)).fetchall()
        invitations = conn.execute("""
            SELECT id, email, role, expires_at FROM org_invitations
            WHERE org_id = ? AND accepted_at IS NULL AND expires_at > ? ORDER BY id DESC
        """, (org["id"], _now())).fetchall()
        keys = conn.execute("""
            SELECT id, name, key_prefix, created_at, last_used_at, revoked_at FROM org_api_keys
            WHERE org_id = ? ORDER BY revoked_at IS NOT NULL, id DESC
        """, (org["id"],)).fetchall()
        pending_request = conn.execute(
            "SELECT * FROM plan_requests WHERE org_id = ? AND status = 'pending' ORDER BY id DESC LIMIT 1",
            (org["id"],)).fetchone()
        # Tous les onglets sont rendus dans la meme page : le changement d'onglet
        # se fait ensuite dans le navigateur, sans nouvelle requete au serveur.
        payments_ = conn.execute(
            "SELECT * FROM payments WHERE org_id = ? AND status <> 'pending' ORDER BY id DESC LIMIT 12",
            (org["id"],)).fetchall()
        stats = org_threat_stats(conn, org["id"])
        # Classement de vigilance (voir vigilance.py) ; les noms d'equipe
        # servent aussi a l'autocompletion de l'onglet Membres.
        vigilance = classement_organisation(conn, org["id"], membres=members)
        usage = month_usage(conn, org["id"])
        orgs = user_orgs(conn, session["user_id"])
        conn.close()
        return render_template(
            "organization.html", org=org, member=member, tab=tab, plan=plan, plans=PLANS,
            plan_order=PLAN_ORDER, members=members, invitations=invitations, keys=keys,
            active_keys=sum(1 for k in keys if not k["revoked_at"]), usage=usage, stats=stats,
            pending_request=pending_request, orgs=orgs, vigilance=vigilance, role_labels=ROLE_LABELS,
            format_price=format_price, format_limit=format_limit, payments=payments_,
            payable_plans=PAYABLE_PLANS, 
            user_name=session.get("user_name"), **extra,
        )

    @app.route("/entreprise")
    @login_required
    def org_home():
        conn = get_db()
        orgs = user_orgs(conn, session["user_id"])
        conn.close()
        wanted = request.args.get("palier")
        wanted = wanted if wanted in PAYABLE_PLANS else None
        if orgs and request.args.get("nouvelle") != "1":
            if wanted:
                return redirect(url_for("org_checkout", org_id=orgs[0]["id"], palier=wanted))
            return redirect(url_for("org_console", org_id=orgs[0]["id"]))
        return render_template("organization_new.html", plans=PLANS, plan_order=PLAN_ORDER,
                               format_price=format_price, format_limit=format_limit, wanted=wanted,
                               payable_plans=PAYABLE_PLANS,
                               error=None, user_name=session.get("user_name"), orgs=orgs)

    @app.route("/entreprise/creer", methods=["POST"])
    @login_required
    def org_create():
        name = request.form.get("name", "").strip()
        phone = request.form.get("contact_phone", "").strip()[:30]
        wanted = request.form.get("palier")
        wanted = wanted if wanted in PAYABLE_PLANS else None
        if not 2 <= len(name) <= 80:
            conn = get_db()
            orgs = user_orgs(conn, session["user_id"])
            conn.close()
            return render_template("organization_new.html", plans=PLANS, plan_order=PLAN_ORDER,
                                   format_price=format_price, format_limit=format_limit, orgs=orgs,
                                   wanted=wanted, payable_plans=PAYABLE_PLANS,
                                   error="Le nom doit faire entre 2 et 80 caractères.",
                                   user_name=session.get("user_name")), 400
        conn = get_db()
        org_id = conn.execute(
            "INSERT INTO organizations (name, plan, contact_phone, created_by, created_at) "
            "VALUES (?, ?, ?, ?, ?) RETURNING id",
            (name, DEFAULT_PLAN, phone or None, session["user_id"], _now())).lastrowid
        conn.execute("INSERT INTO org_members (org_id, user_id, role, joined_at) VALUES (?, ?, 'owner', ?)",
                     (org_id, session["user_id"], _now()))
        conn.commit()
        conn.close()
        if wanted:
            return redirect(url_for("org_checkout", org_id=org_id, palier=wanted))
        return redirect(url_for("org_console", org_id=org_id))

    @app.route("/entreprise/<int:org_id>")
    @login_required
    def org_console(org_id):
        tab = request.args.get("onglet", "apercu")
        if tab not in ("apercu", "vigilance", "membres", "cles", "abonnement"):
            tab = "apercu"
        conn, org, member = load_org_for(org_id)
        kind, text = PAYMENT_MESSAGES.get(request.args.get("paiement"), (None, None))
        extra = {kind: text} if kind else {}
        return render_console(conn, org, member, tab, **extra)

    # ---- Membres ------------------------------------------------------------
    @app.route("/entreprise/<int:org_id>/membres/inviter", methods=["POST"])
    @login_required
    def org_invite(org_id):
        conn, org, member = load_org_for(org_id, "admin")
        email = request.form.get("email", "").strip().lower()
        role = request.form.get("role", "member")
        if role not in ("member", "admin") or (role == "admin" and member["role"] != "owner"):
            role = "member"
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
            return render_console(conn, org, member, "membres", error="Adresse email invalide.")
        if not limiter.hit(f"invite:{org_id}"):
            return render_console(conn, org, member, "membres", error="Trop d'invitations envoyées. Réessayez dans une heure.")
        max_members = get_plan(org["plan"])["max_members"]
        if max_members is not None and count_members(conn, org_id) >= max_members:
            return render_console(conn, org, member, "membres",
                                  error=f"Votre palier est limité à {max_members} membres. Passez au palier supérieur dans l'onglet Abonnement.")
        existing = conn.execute("""
            SELECT 1 FROM org_members m JOIN users u ON u.id = m.user_id
            WHERE m.org_id = ? AND u.email = ?""", (org_id, email)).fetchone()
        if existing:
            return render_console(conn, org, member, "membres", error="Cette personne est déjà membre.")

        token = secrets.token_urlsafe(32)
        expires = (datetime.now() + timedelta(days=INVITATION_DAYS)).strftime("%Y-%m-%d %H:%M:%S")
        conn.execute(
            "INSERT INTO org_invitations (org_id, email, role, token_hash, created_by, created_at, expires_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?) RETURNING id",
            (org_id, email, role, hash_secret(token), session["user_id"], _now(), expires))
        conn.commit()
        link = f"{base_url()}/entreprise/invitation/{token}"
        body = (
            f"Bonjour,\n\n{session.get('user_name') or 'Un administrateur'} vous invite à rejoindre "
            f"« {org['name']} » sur FishGuard, la protection anti-phishing et anti-arnaques Mobile Money.\n\n"
            f"Acceptez l'invitation (valable {INVITATION_DAYS} jours) :\n{link}\n\n"
            "Si vous n'avez pas encore de compte, créez-le avec cette même adresse email.\n\n"
            "Si vous n'attendiez pas cette invitation, ignorez ce message.\n— FishGuard"
        )
        threading.Thread(target=send_email, args=(email, f"Invitation à rejoindre {org['name']} sur FishGuard", body),
                         daemon=True).start()
        return render_console(conn, org, member, "membres", invite_link=link, invite_email=email)

    @app.route("/entreprise/invitation/<token>")
    @login_required
    def org_accept_invitation(token):
        conn = get_db()
        inv = conn.execute(
            "SELECT * FROM org_invitations WHERE token_hash = ? AND accepted_at IS NULL AND expires_at > ?",
            (hash_secret(token), _now())).fetchone()
        user = conn.execute("SELECT email FROM users WHERE id = ?", (session["user_id"],)).fetchone()
        if not inv:
            conn.close()
            return render_template("organization_message.html", user_name=session.get("user_name"),
                                   title="Invitation invalide",
                                   message="Ce lien d'invitation est invalide, a déjà été utilisé ou a expiré. Demandez-en un nouveau à votre administrateur."), 400
        if user["email"].lower() != inv["email"].lower():
            conn.close()
            return render_template("organization_message.html", user_name=session.get("user_name"),
                                   title="Mauvais compte",
                                   message=f"Cette invitation a été envoyée à une autre adresse email. Connectez-vous avec le compte {inv['email']} pour l'accepter."), 403
        org = conn.execute("SELECT * FROM organizations WHERE id = ?", (inv["org_id"],)).fetchone()
        max_members = get_plan(org["plan"])["max_members"]
        if max_members is not None and count_members(conn, org["id"]) >= max_members:
            conn.close()
            return render_template("organization_message.html", user_name=session.get("user_name"),
                                   title="Organisation complète",
                                   message="Cette organisation a atteint le nombre maximal de membres de son palier. Prévenez son administrateur."), 409
        conn.execute("""
            INSERT INTO org_members (org_id, user_id, role, joined_at) VALUES (?, ?, ?, ?)
            ON CONFLICT (org_id, user_id) DO NOTHING""", (inv["org_id"], session["user_id"], inv["role"], _now()))
        conn.execute("UPDATE org_invitations SET accepted_at = ? WHERE id = ?", (_now(), inv["id"]))
        conn.commit()
        conn.close()
        return redirect(url_for("org_console", org_id=inv["org_id"]))

    @app.route("/entreprise/<int:org_id>/invitations/<int:inv_id>/annuler", methods=["POST"])
    @login_required
    def org_cancel_invitation(org_id, inv_id):
        conn, org, member = load_org_for(org_id, "admin")
        conn.execute("DELETE FROM org_invitations WHERE id = ? AND org_id = ? AND accepted_at IS NULL", (inv_id, org_id))
        conn.commit()
        return render_console(conn, org, member, "membres", notice="Invitation annulée.")

    @app.route("/entreprise/<int:org_id>/membres/<int:user_id>/retirer", methods=["POST"])
    @login_required
    def org_remove_member(org_id, user_id):
        conn, org, member = load_org_for(org_id)
        target = membership(conn, org_id, user_id)
        leaving_self = user_id == session["user_id"]
        if not target:
            conn.close()
            abort(404)
        if target["role"] == "owner":
            return render_console(conn, org, member, "membres", error="Le propriétaire ne peut pas être retiré.")
        if not leaving_self and (member["role"] == "member"
                                 or (member["role"] == "admin" and target["role"] == "admin")):
            conn.close()
            abort(403)
        conn.execute("DELETE FROM org_members WHERE org_id = ? AND user_id = ?", (org_id, user_id))
        conn.commit()
        if leaving_self:
            conn.close()
            return redirect(url_for("org_home"))
        return render_console(conn, org, member, "membres", notice="Membre retiré.")

    @app.route("/entreprise/<int:org_id>/membres/<int:user_id>/role", methods=["POST"])
    @login_required
    def org_change_role(org_id, user_id):
        conn, org, member = load_org_for(org_id, "owner")
        role = request.form.get("role")
        target = membership(conn, org_id, user_id)
        if not target or target["role"] == "owner" or role not in ("admin", "member"):
            conn.close()
            abort(400)
        conn.execute("UPDATE org_members SET role = ? WHERE org_id = ? AND user_id = ?", (role, org_id, user_id))
        conn.commit()
        return render_console(conn, org, member, "membres", notice="Rôle mis à jour.")

    # ---- Cles API -----------------------------------------------------------
    @app.route("/entreprise/<int:org_id>/cles/creer", methods=["POST"])
    @login_required
    def org_create_key(org_id):
        conn, org, member = load_org_for(org_id, "admin")
        name = request.form.get("name", "").strip()[:60] or "Clé sans nom"
        max_keys = get_plan(org["plan"])["max_api_keys"]
        if max_keys is not None and count_active_keys(conn, org_id) >= max_keys:
            return render_console(conn, org, member, "cles",
                                  error=f"Votre palier est limité à {max_keys} clé(s) active(s). Révoquez une clé ou passez au palier supérieur.")
        raw = ORG_KEY_PREFIX + secrets.token_hex(24)
        conn.execute(
            "INSERT INTO org_api_keys (org_id, name, key_prefix, key_hash, created_by, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?) RETURNING id",
            (org_id, name, raw[:12], hash_secret(raw), session["user_id"], _now()))
        conn.commit()
        return render_console(conn, org, member, "cles", new_key=raw, new_key_name=name)

    @app.route("/entreprise/<int:org_id>/cles/<int:key_id>/revoquer", methods=["POST"])
    @login_required
    def org_revoke_key(org_id, key_id):
        conn, org, member = load_org_for(org_id, "admin")
        conn.execute("UPDATE org_api_keys SET revoked_at = ? WHERE id = ? AND org_id = ? AND revoked_at IS NULL",
                     (_now(), key_id, org_id))
        conn.commit()
        return render_console(conn, org, member, "cles", notice="Clé révoquée : elle ne fonctionne plus.")

    # ---- Abonnement ---------------------------------------------------------
    @app.route("/entreprise/<int:org_id>/abonnement/demande", methods=["POST"])
    @login_required
    def org_request_plan(org_id):
        conn, org, member = load_org_for(org_id, "admin")
        plan_code = request.form.get("plan")
        phone = request.form.get("contact_phone", "").strip()[:30]
        message = request.form.get("message", "").strip()[:1000]
        if plan_code not in PLANS or plan_code == org["plan"]:
            return render_console(conn, org, member, "abonnement", error="Choisissez un autre palier.")
        if not phone:
            return render_console(conn, org, member, "abonnement",
                                  error="Indiquez un numéro de téléphone (WhatsApp ou Mobile Money) pour que nous finalisions l'abonnement.")
        conn.execute("UPDATE plan_requests SET status = 'replaced', handled_at = ? WHERE org_id = ? AND status = 'pending'",
                     (_now(), org_id))
        conn.execute(
            "INSERT INTO plan_requests (org_id, requested_plan, requested_by, contact_phone, message, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?) RETURNING id",
            (org_id, plan_code, session["user_id"], phone, message, _now()))
        conn.commit()
        admin_to = app.config.get("FISHGUARD_SALES_EMAIL")
        if admin_to:
            body = (f"Demande de palier {PLANS[plan_code]['name']} pour « {org['name']} » (#{org_id}).\n"
                    f"Demandeur : {session.get('user_email')}\nTéléphone : {phone}\nMessage : {message or '-'}\n\n"
                    f"Traiter : {base_url()}/admin/entreprises")
            threading.Thread(target=send_email, args=(admin_to, f"[FishGuard] Demande {PLANS[plan_code]['name']} — {org['name']}", body),
                             daemon=True).start()
        return render_console(conn, org, member, "abonnement",
                              notice="Demande envoyée. L'équipe FishGuard vous contacte sous 24 h ouvrées pour finaliser le paiement (Mobile Money ou virement).")

    # ---- Paiement en ligne (voir payments.py) --------------------------------
    def checkout_page(conn, org, member, plan_code, error=None, status=200):
        orgs = user_orgs(conn, session["user_id"])
        conn.close()
        return render_template(
            "organization_checkout.html", org=org, member=member, plan_code=plan_code,
            plan=PLANS[plan_code], current=get_plan(org["plan"]), periods=PERIODS, orgs=orgs,
            provider=provider(), format_price=format_price, format_limit=format_limit,
            error=error, user_name=session.get("user_name")), status

    @app.route("/entreprise/<int:org_id>/abonnement/payer", methods=["GET", "POST"])
    @login_required
    def org_checkout(org_id):
        conn, org, member = load_org_for(org_id, "admin")
        plan_code = request.values.get("palier")
        if plan_code not in PAYABLE_PLANS:
            conn.close()
            return redirect(url_for("org_console", org_id=org_id, onglet="abonnement"))
        if request.method == "GET":
            return checkout_page(conn, org, member, plan_code)
        payment_provider = provider()
        if payment_provider is None:
            return checkout_page(conn, org, member, plan_code, "Le paiement en ligne n'est pas encore ouvert.", 503)
        try:
            months = int(request.form.get("mois", "1"))
        except ValueError:
            months = 0
        if months not in PERIODS:
            return checkout_page(conn, org, member, plan_code, "Choisissez une durée proposée.", 400)
        if not limiter.hit(f"pay:{session['user_id']}"):
            return checkout_page(conn, org, member, plan_code, "Trop de tentatives. Réessayez dans une heure.", 429)
        plan = PLANS[plan_code]
        amount = plan["price_fcfa_month"] * months
        reference = secrets.token_urlsafe(18)
        conn.execute(
            "INSERT INTO payments (reference, org_id, plan, months, amount, provider, created_by, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?) RETURNING id",
            (reference, org_id, plan_code, months, amount, payment_provider.name, session["user_id"], _now()))
        conn.commit()
        user = conn.execute("SELECT email, display_name FROM users WHERE id = ?", (session["user_id"],)).fetchone()
        names = (user["display_name"] or "").split(None, 1)
        customer = {"email": user["email"], "firstname": names[0] if names else "Client",
                    "lastname": names[1] if len(names) > 1 else org["name"][:40]}
        try:
            tx_id, url = payment_provider.create_checkout(
                amount=amount, customer=customer,
                description=f"FishGuard {plan['name']} - {months} mois - {org['name']}"[:120],
                callback_url=f"{base_url()}/paiement/retour/{reference}")
        except PaymentError as e:
            print(f"[PAIEMENT] Echec creation ({org_id}, {plan_code}) : {e}")
            conn.execute("UPDATE payments SET status = 'failed' WHERE reference = ?", (reference,))
            conn.commit()
            return checkout_page(conn, org, member, plan_code,
                                 "Le service de paiement ne répond pas pour le moment. Réessayez dans quelques minutes.", 502)
        if url is None:  # simulation
            url = url_for("payment_simulation", reference=reference)
        conn.execute("UPDATE payments SET provider_tx_id = ?, payment_url = ? WHERE reference = ?",
                     (tx_id, url, reference))
        conn.commit()
        conn.close()
        return redirect(url)

    def payment_by_ref(conn, reference):
        return conn.execute("SELECT * FROM payments WHERE reference = ?", (reference,)).fetchone()

    @app.route("/paiement/retour/<reference>")
    def payment_return(reference):
        """Retour du client depuis la page FedaPay. Les parametres ajoutes par
        FedaPay (status, id) sont ignores : on relit la transaction."""
        conn = get_db()
        payment = payment_by_ref(conn, reference)
        if not payment:
            conn.close()
            abort(404)
        try:
            status = apply_if_paid(conn, provider(), payment)
        except PaymentError as e:
            print(f"[PAIEMENT] Verification impossible ({reference[:6]}) : {e}")
            status = "pending"
        conn.close()
        return redirect(url_for("org_console", org_id=payment["org_id"], onglet="abonnement", paiement=status))

    @app.route("/paiement/webhook", methods=["POST"])
    def payment_webhook():
        """Notification FedaPay. On n'en croit pas le contenu : on n'y prend
        que l'identifiant de transaction, puis on relit la transaction."""
        data = request.get_json(silent=True) or {}
        entity = data.get("entity") if isinstance(data.get("entity"), dict) else data
        tx_id = str(entity.get("id") or "")
        if not tx_id:
            return jsonify({"ok": True})
        conn = get_db()
        current = provider()
        payment = conn.execute("SELECT * FROM payments WHERE provider_tx_id = ? AND provider = ?",
                               (tx_id, current.name if current else "")).fetchone()
        if payment:
            try:
                apply_if_paid(conn, provider(), payment)
            except PaymentError as e:
                print(f"[PAIEMENT] Webhook, verification impossible : {e}")
        conn.close()
        return jsonify({"ok": True})

    @app.route("/paiement/simulation/<reference>", methods=["GET", "POST"])
    @login_required
    def payment_simulation(reference):
        """Fausse page de paiement, seulement sans cle FedaPay (local, tests)."""
        payment_provider = provider()
        if payment_provider is None or payment_provider.name != "simulation":
            abort(404)
        conn = get_db()
        payment = payment_by_ref(conn, reference)
        if not payment or not membership(conn, payment["org_id"], session["user_id"]):
            conn.close()
            abort(404)
        if request.method == "POST":
            conn.close()
            payment_provider.settle(payment["provider_tx_id"],
                                    "approved" if request.form.get("action") == "payer" else "canceled")
            return redirect(url_for("payment_return", reference=reference))
        org = conn.execute("SELECT * FROM organizations WHERE id = ?", (payment["org_id"],)).fetchone()
        conn.close()
        return render_template("payment_simulation.html", payment=payment, plan=PLANS[payment["plan"]], org=org)

    # ---- Administration FishGuard ------------------------------------------
    @app.route("/admin/entreprises")
    @login_required
    def admin_orgs():
        if not is_admin():
            abort(403)
        conn = get_db()
        orgs = conn.execute("""
            SELECT o.*, (SELECT COUNT(*) FROM org_members m WHERE m.org_id = o.id) members,
                   (SELECT count FROM org_usage u WHERE u.org_id = o.id AND u.month = ?) usage
            FROM organizations o ORDER BY o.id DESC""", (_month(),)).fetchall()
        requests_ = conn.execute("""
            SELECT r.*, o.name org_name, o.plan current_plan, u.email requester FROM plan_requests r
            JOIN organizations o ON o.id = r.org_id LEFT JOIN users u ON u.id = r.requested_by
            WHERE r.status = 'pending' ORDER BY r.id""").fetchall()
        conn.close()
        return render_template("admin_organizations.html", orgs=orgs, requests=requests_, plans=PLANS,
                               plan_order=PLAN_ORDER, user_name=session.get("user_name"))

    @app.route("/admin/entreprises/<int:org_id>/palier", methods=["POST"])
    @login_required
    def admin_set_plan(org_id):
        if not is_admin():
            abort(403)
        plan_code = request.form.get("plan")
        if plan_code not in PLANS:
            abort(400)
        conn = get_db()
        # Palier pose a la main (virement, devis) : pas d'echeance automatique
        conn.execute("UPDATE organizations SET plan = ?, plan_expires_at = NULL WHERE id = ?", (plan_code, org_id))
        conn.execute("UPDATE plan_requests SET status = 'done', handled_at = ? WHERE org_id = ? AND status = 'pending'",
                     (_now(), org_id))
        conn.commit()
        conn.close()
        return redirect(url_for("admin_orgs"))

    # ---- API ----------------------------------------------------------------
    @app.route("/api/org/usage")
    def api_org_usage():
        """Consommation du mois pour une cle d'organisation (en-tete X-API-Key)."""
        conn = get_db()
        org, key = resolve_org_key(conn, request.headers.get("X-API-Key", ""))
        if not org:
            conn.close()
            return jsonify({"error": "cle d'organisation requise"}), 401
        plan = get_plan(org["plan"])
        used = month_usage(conn, org["id"])
        conn.close()
        return jsonify({"organization": org["name"], "plan": org["plan"], "month": _month(),
                        "used": used, "quota": plan["monthly_api_quota"]})

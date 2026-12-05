"""Espace Entreprise : organisations, membres, cles API, quotas, paliers."""
import re
import uuid

import pytest

import plans


def login(client, email, password):
    res = client.post("/login", data={"email": email, "password": password})
    assert res.status_code == 302


def new_account(client, app_module):
    email = f"org-{uuid.uuid4().hex[:10]}@example.com"
    res = client.post("/register", data={"email": email, "password": "motdepasse-solide", "display_name": "Membre", "accept_terms": "1"})
    assert res.status_code == 302, res.data
    client.get("/logout")
    return email, "motdepasse-solide"


@pytest.fixture
def no_email(app_module, monkeypatch):
    import organizations
    sent = []

    class InlineThread:
        def __init__(self, target, args=(), daemon=None):
            self.target, self.args = target, args

        def start(self):
            sent.append(self.args)

    monkeypatch.setattr(app_module, "send_verification_email", lambda *a, **k: None)
    monkeypatch.setattr(organizations.threading, "Thread", InlineThread)
    return sent


def create_org(client, name="Banque Test"):
    res = client.post("/entreprise/creer", data={"name": name})
    assert res.status_code == 302
    return int(re.search(r"/entreprise/(\d+)", res.headers["Location"]).group(1))


def create_key(client, org_id):
    res = client.post(f"/entreprise/{org_id}/cles/creer", data={"name": "Serveur"})
    assert res.status_code == 200
    return re.search(r"fgo_[0-9a-f]{48}", res.get_data(as_text=True)).group(0)


def test_entreprise_exige_connexion(client):
    res = client.get("/entreprise")
    assert res.status_code == 302 and "/login" in res.headers["Location"]


def test_creation_et_console(client, user, no_email):
    email, password, _ = user
    login(client, email, password)
    assert "Créer" in client.get("/entreprise").get_data(as_text=True)
    org_id = create_org(client)
    for tab in ("apercu", "membres", "cles", "abonnement"):
        res = client.get(f"/entreprise/{org_id}", query_string={"onglet": tab})
        assert res.status_code == 200, tab
        assert "Banque Test" in res.get_data(as_text=True)
    # Une fois membre, /entreprise mene directement a la console
    assert client.get("/entreprise").headers["Location"].endswith(f"/entreprise/{org_id}")


def test_nom_invalide_refuse(client, user, no_email):
    login(client, *user[:2])
    assert client.post("/entreprise/creer", data={"name": "x"}).status_code == 400


def test_non_membre_recoit_404(client, user, app_module, no_email):
    login(client, *user[:2])
    org_id = create_org(client)
    client.get("/logout")
    other = new_account(client, app_module)
    login(client, *other)
    assert client.get(f"/entreprise/{org_id}").status_code == 404
    assert client.post(f"/entreprise/{org_id}/cles/creer").status_code == 404


def test_invitation_reservee_a_la_bonne_adresse(client, user, app_module, no_email):
    invited = new_account(client, app_module)
    intruder = new_account(client, app_module)
    login(client, *user[:2])
    org_id = create_org(client)
    res = client.post(f"/entreprise/{org_id}/membres/inviter", data={"email": invited[0], "role": "member"})
    link = re.search(r"/entreprise/invitation/[\w-]+", res.get_data(as_text=True)).group(0)
    assert no_email[-1][0] == invited[0]
    client.get("/logout")

    login(client, *intruder)
    assert client.get(link).status_code == 403
    client.get("/logout")

    login(client, *invited)
    assert client.get(link).status_code == 302
    assert client.get(f"/entreprise/{org_id}").status_code == 200
    # Lien a usage unique
    assert client.get(link).status_code == 400
    # Un simple membre ne gere ni les cles ni les invitations
    assert client.post(f"/entreprise/{org_id}/cles/creer").status_code == 403
    assert client.post(f"/entreprise/{org_id}/membres/inviter", data={"email": "a@b.co"}).status_code == 403


def test_limite_de_membres_du_palier(client, user, app_module, no_email, monkeypatch):
    monkeypatch.setitem(plans.PLANS["corail"], "max_members", 1)
    login(client, *user[:2])
    org_id = create_org(client)
    res = client.post(f"/entreprise/{org_id}/membres/inviter", data={"email": "x@example.com"})
    assert "limité à 1 membres" in res.get_data(as_text=True)
    assert not any("Invitation" in str(a) for a in no_email)


def test_cle_organisation_quota_et_entetes(client, user, app_module, no_email, monkeypatch):
    monkeypatch.setitem(plans.PLANS["corail"], "monthly_api_quota", 2)
    login(client, *user[:2])
    org_id = create_org(client)
    key = create_key(client, org_id)
    client.get("/logout")

    headers = {"X-API-Key": key}
    body = {"text": "Bonjour, la reunion est decalee a 15h demain.", "channel": "sms"}
    r1 = client.post("/api/analyze", json=body, headers=headers)
    assert r1.status_code == 200
    assert r1.headers["X-FishGuard-Usage"] == "1" and r1.headers["X-FishGuard-Quota"] == "2"
    assert client.post("/api/analyze", json=body, headers=headers).status_code == 200
    r3 = client.post("/api/analyze", json=body, headers=headers)
    assert r3.status_code == 429
    assert r3.get_json()["quota"] == 2

    usage = client.get("/api/org/usage", headers=headers).get_json()
    assert usage["used"] == 2 and usage["quota"] == 2

    conn = app_module.get_db()
    rows = conn.execute("SELECT org_id FROM analyses WHERE org_id = ?", (org_id,)).fetchall()
    stored = conn.execute("SELECT key_hash FROM org_api_keys WHERE org_id = ?", (org_id,)).fetchone()
    conn.close()
    assert len(rows) == 2
    assert stored["key_hash"] != key  # la cle n'est jamais stockee en clair


def test_cle_revoquee_et_inconnue(client, user, app_module, no_email):
    login(client, *user[:2])
    org_id = create_org(client)
    key = create_key(client, org_id)
    conn = app_module.get_db()
    key_id = conn.execute("SELECT id FROM org_api_keys WHERE org_id = ?", (org_id,)).fetchone()["id"]
    conn.close()
    client.post(f"/entreprise/{org_id}/cles/{key_id}/revoquer")
    client.get("/logout")
    body = {"text": "test de cle revoquee", "channel": "sms"}
    assert client.post("/api/analyze", json=body, headers={"X-API-Key": key}).status_code == 401
    assert client.post("/api/analyze", json=body, headers={"X-API-Key": "fgo_" + "0" * 48}).status_code == 401


def test_limite_de_cles(client, user, no_email):
    login(client, *user[:2])
    org_id = create_org(client)
    create_key(client, org_id)
    res = client.post(f"/entreprise/{org_id}/cles/creer", data={"name": "deuxieme"})
    assert "limité à 1 clé" in res.get_data(as_text=True)


def test_statistiques_sans_texte_des_messages(client, user, app_module, no_email):
    login(client, *user[:2])
    org_id = create_org(client)
    key = create_key(client, org_id)
    secret_text = "SECRET-UNIQUE-42 votre compte Mobile Money est bloque, envoyez votre code PIN"
    client.post("/api/analyze", json={"text": secret_text, "channel": "sms"}, headers={"X-API-Key": key})
    page = client.get(f"/entreprise/{org_id}").get_data(as_text=True)
    assert "SECRET-UNIQUE-42" not in page


def test_demande_de_palier_puis_activation_admin(client, user, app_module, no_email, monkeypatch):
    app_module.app.config["FISHGUARD_SALES_EMAIL"] = "ventes@example.com"
    login(client, *user[:2])
    org_id = create_org(client)
    res = client.post(f"/entreprise/{org_id}/abonnement/demande", data={"plan": "silure"})
    assert "numéro de téléphone" in res.get_data(as_text=True)
    res = client.post(f"/entreprise/{org_id}/abonnement/demande",
                      data={"plan": "silure", "contact_phone": "+228 90 00 00 00"})
    assert "Demande envoyée" in res.get_data(as_text=True)
    assert no_email[-1][0] == "ventes@example.com"

    # Un client ne peut pas s'attribuer un palier lui-meme
    monkeypatch.setattr(app_module, "ADMIN_EMAILS", {"admin@fishguard.example"})
    assert client.post(f"/admin/entreprises/{org_id}/palier", data={"plan": "caviar"}).status_code == 403
    assert client.get("/admin/entreprises").status_code == 403

    monkeypatch.setattr(app_module, "ADMIN_EMAILS", {user[0].lower()})
    assert "Silure" in client.get("/admin/entreprises").get_data(as_text=True)
    assert client.post(f"/admin/entreprises/{org_id}/palier", data={"plan": "silure"}).status_code == 302
    conn = app_module.get_db()
    org = conn.execute("SELECT plan FROM organizations WHERE id = ?", (org_id,)).fetchone()
    req = conn.execute("SELECT status FROM plan_requests WHERE org_id = ?", (org_id,)).fetchone()
    conn.close()
    assert org["plan"] == "silure" and req["status"] == "done"


def test_csrf_sur_les_actions_entreprise(client, user, no_email):
    login(client, *user[:2])
    org_id = create_org(client)
    res = client.post(f"/entreprise/{org_id}/cles/creer", headers={"Origin": "https://pirate.example"})
    assert res.status_code == 403


def test_format_des_prix():
    assert plans.format_price(plans.PLANS["corail"]) == "Gratuit"
    assert plans.format_price(plans.PLANS["enterprise"]) == "Sur devis"
    assert plans.format_price({"price_fcfa_month": 25000}) == "25 000 FCFA / mois"
    assert plans.format_limit(None) == "Illimité"


def test_tous_les_onglets_dans_une_seule_page(client, user, no_email):
    """Le changement d'onglet se fait dans le navigateur : chaque onglet est
    deja dans la page, seul celui demande est visible."""
    login(client, *user[:2])
    org_id = create_org(client)
    html = client.get(f"/entreprise/{org_id}?onglet=membres").get_data(as_text=True)
    for tab in ("apercu", "vigilance", "membres", "cles", "abonnement"):
        assert f'data-onglet="{tab}"' in html, tab
    assert 'data-onglet="membres">' in html
    assert 'data-onglet="apercu" hidden>' in html
    assert "Menaces bloquées" in html and "Classement des équipes" in html and "Créer une clé API" in html

"""Pages juridiques, consentement a l'inscription et droits des personnes."""
import json
import re
import uuid
from datetime import datetime, timedelta

import legal


def login(client, email, password):
    assert client.post("/login", data={"email": email, "password": password}).status_code == 302


def test_pages_publiques(client):
    for path, title in (("/conditions", "Conditions générales"),
                        ("/confidentialite", "Politique de confidentialité"),
                        ("/mentions-legales", "Mentions légales")):
        res = client.get(path)
        assert res.status_code == 200, path
        assert title in res.get_data(as_text=True)


def test_champs_editeur_a_completer_puis_configures(client, monkeypatch):
    assert "[à compléter]" in client.get("/mentions-legales").get_data(as_text=True)
    monkeypatch.setenv("LEGAL_EDITOR_NAME", "FishGuard SARL")
    monkeypatch.setenv("LEGAL_EMAIL", "contact@exemple.tg")
    page = client.get("/mentions-legales").get_data(as_text=True)
    assert "FishGuard SARL" in page
    assert "contact@exemple.tg" in client.get("/confidentialite").get_data(as_text=True)


def test_pas_de_declaration_ipdcp_affirmee_sans_reference(client, monkeypatch):
    monkeypatch.delenv("LEGAL_IPDCP_REF", raising=False)
    assert "formalités préalables" not in client.get("/confidentialite").get_data(as_text=True)
    monkeypatch.setenv("LEGAL_IPDCP_REF", "Récépissé n° 42")
    assert "Récépissé n° 42" in client.get("/confidentialite").get_data(as_text=True)


def test_credit_cc_by_stop_arnaque(client):
    page = client.get("/mentions-legales").get_data(as_text=True)
    assert "Stop Arnaque 237" in page and "CC BY 4.0" in page


def test_cgv_affichent_les_prix_des_paliers(client):
    page = client.get("/conditions").get_data(as_text=True)
    assert "25 000 FCFA / mois" in page and "Sur devis" in page


def test_liens_juridiques_a_l_inscription(client):
    page = client.get("/register").get_data(as_text=True)
    assert 'name="accept_terms"' in page and 'href="/confidentialite"' in page
    assert 'href="/mentions-legales"' in client.get("/login").get_data(as_text=True)


def test_inscription_sans_accepter_les_conditions(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module, "send_verification_email", lambda *a, **k: None)
    email = f"cgu-{uuid.uuid4().hex[:8]}@example.com"
    res = client.post("/register", data={"email": email, "password": "motdepasse-solide"})
    assert res.status_code == 400
    conn = app_module.get_db()
    assert conn.execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone() is None
    conn.close()


def test_acceptation_enregistree(user, app_module):
    conn = app_module.get_db()
    row = conn.execute("SELECT terms_accepted_at, terms_version FROM users WHERE email = ?", (user[0],)).fetchone()
    conn.close()
    assert row["terms_accepted_at"] and row["terms_version"] == legal.TERMS_VERSION


def test_export_de_mes_donnees(client, user):
    email, password, api_key = user
    client.post("/api/analyze", json={"text": "TEXTE-EXPORT votre colis est bloque", "channel": "sms"},
                headers={"X-API-Key": api_key})
    assert client.get("/settings/mes-donnees/export").status_code == 302  # connexion requise
    login(client, email, password)
    res = client.get("/settings/mes-donnees/export")
    assert res.status_code == 200
    assert "attachment" in res.headers["Content-Disposition"]
    data = json.loads(res.get_data(as_text=True))
    assert data["compte"]["email"] == email
    assert any("TEXTE-EXPORT" in a["text"] for a in data["analyses"])
    assert "password_hash" not in data["compte"] and "api_key" not in data["compte"]


def test_suppression_de_compte(client, user, app_module):
    email, password, api_key = user
    client.post("/api/analyze", json={"text": "message a supprimer", "channel": "sms"}, headers={"X-API-Key": api_key})
    login(client, email, password)
    client.post("/entreprise/creer", data={"name": "Ma petite asso"})
    assert client.post("/settings/supprimer-compte", data={"password": "mauvais"}).status_code == 403

    conn = app_module.get_db()
    uid = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()["id"]
    conn.close()
    res = client.post("/settings/supprimer-compte", data={"password": password})
    assert res.status_code == 302 and res.headers["Location"].endswith("/compte-supprime")

    conn = app_module.get_db()
    assert conn.execute("SELECT 1 FROM users WHERE id = ?", (uid,)).fetchone() is None
    assert conn.execute("SELECT 1 FROM analyses WHERE user_id = ?", (uid,)).fetchone() is None
    assert conn.execute("SELECT 1 FROM org_members WHERE user_id = ?", (uid,)).fetchone() is None
    conn.close()
    assert client.get("/settings").status_code == 302  # session fermee
    assert client.post("/login", data={"email": email, "password": password}).status_code == 401


def test_suppression_bloquee_si_organisation_avec_membres(client, user, app_module, monkeypatch):
    import organizations

    class NoThread:
        def __init__(self, *a, **k): pass
        def start(self): pass

    monkeypatch.setattr(organizations.threading, "Thread", NoThread)
    monkeypatch.setattr(app_module, "send_verification_email", lambda *a, **k: None)
    other = f"membre-{uuid.uuid4().hex[:8]}@example.com"
    client.post("/register", data={"email": other, "password": "motdepasse-solide", "accept_terms": "1"})
    client.get("/logout")

    login(client, user[0], user[1])
    res = client.post("/entreprise/creer", data={"name": "Banque Test"})
    org_id = int(re.search(r"/entreprise/(\d+)", res.headers["Location"]).group(1))
    page = client.post(f"/entreprise/{org_id}/membres/inviter", data={"email": other}).get_data(as_text=True)
    link = re.search(r"/entreprise/invitation/[\w-]+", page).group(0)
    client.get("/logout")
    login(client, other, "motdepasse-solide")
    client.get(link)
    client.get("/logout")

    login(client, user[0], user[1])
    assert "Banque Test" in client.get("/settings/supprimer-compte").get_data(as_text=True)
    assert client.post("/settings/supprimer-compte", data={"password": user[1]}).status_code == 409


def test_purge_du_texte_apres_la_duree_de_conservation(app_module):
    old = (datetime.now() - timedelta(days=legal.RETENTION_DAYS + 5)).strftime("%Y-%m-%d %H:%M:%S")
    recent = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn = app_module.get_db()
    ids = []
    for ts in (old, recent):
        ids.append(conn.execute(
            "INSERT INTO analyses (channel, sender, text, score, label, reasons, timestamp) "
            "VALUES ('sms', 'x', 'texte prive', 0.9, 'PHISHING', '', ?) RETURNING id", (ts,)).lastrowid)
    conn.commit()
    legal.purge_old_texts(conn)
    rows = {r["id"]: r for r in conn.execute(
        "SELECT id, text, label FROM analyses WHERE id IN (?, ?)", tuple(ids)).fetchall()}
    conn.close()
    assert rows[ids[0]]["text"] == legal.PURGED_TEXT and rows[ids[0]]["label"] == "PHISHING"
    assert rows[ids[1]]["text"] == "texte prive"


def test_urlscan_non_public():
    import inspect
    import threat_intel
    src = inspect.getsource(threat_intel)
    assert '"visibility": "public"' not in src

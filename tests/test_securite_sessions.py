"""Phase securite 2 : sessions revocables, limitation de debit etendue,
en-tetes de securite et minimisation des donnees."""
from types import SimpleNamespace

import pytest

from security import client_ip, hash_token, mask_email, clean_header

SITE = "http://localhost"


def login(client, email, password):
    return client.post("/login", data={"email": email, "password": password})


def test_changer_mot_de_passe_deconnecte_les_autres_appareils(app_module, user):
    email, password, _ = user
    telephone = app_module.app.test_client()
    ordinateur = app_module.app.test_client()
    assert login(telephone, email, password).status_code == 302
    assert login(ordinateur, email, password).status_code == 302

    res = ordinateur.post("/settings/change-password", data={
        "current_password": password, "new_password": "nouveau-mdp-solide",
        "confirm_password": "nouveau-mdp-solide",
    })
    assert res.status_code == 302
    # L'appareil qui a change le mot de passe reste connecte...
    assert ordinateur.get("/settings").status_code == 200
    # ...l'autre est deconnecte.
    res = telephone.get("/settings")
    assert res.status_code == 302 and "/login" in res.headers["Location"]


def test_deconnecter_tous_les_appareils(app_module, user):
    email, password, _ = user
    a = app_module.app.test_client()
    b = app_module.app.test_client()
    login(a, email, password)
    login(b, email, password)
    assert a.post("/settings/logout-everywhere").status_code == 302
    assert a.get("/settings").status_code == 302
    assert b.get("/settings").status_code == 302
    # Une nouvelle connexion fonctionne normalement.
    login(b, email, password)
    assert b.get("/settings").status_code == 200


def test_reinitialisation_deconnecte_les_sessions(app_module, client, user, monkeypatch):
    email, password, _ = user
    autre = app_module.app.test_client()
    login(autre, email, password)
    conn = app_module.get_db()
    uid = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()["id"]
    conn.close()
    token = app_module.create_email_token(uid, "reset", hours_valid=1)
    res = client.post(f"/reset-password/{token}", data={"password": "encore-un-autre-mdp"})
    assert res.status_code == 200
    assert autre.get("/settings").status_code == 302


def test_jetons_email_stockes_en_empreinte(app_module, user):
    email, _, _ = user
    conn = app_module.get_db()
    uid = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()["id"]
    conn.close()
    token = app_module.create_email_token(uid, "verify")
    conn = app_module.get_db()
    stored = conn.execute("SELECT token FROM email_tokens WHERE user_id = ? ORDER BY id DESC", (uid,)).fetchone()["token"]
    conn.close()
    assert stored == hash_token(token) and stored != token
    assert app_module.consume_email_token(token, "verify") == uid
    assert app_module.consume_email_token(token, "verify") is None  # usage unique


def test_analyse_limitee_par_cle(app_module, client, user, monkeypatch):
    _, _, api_key = user
    monkeypatch.setattr(app_module.ANALYZE_LIMITER, "limit", 3)
    codes = [client.post("/api/analyze", json={"text": "bonjour", "channel": "sms"},
                         headers={"X-API-Key": api_key}).status_code for _ in range(4)]
    assert codes[:3] == [200, 200, 200]
    assert codes[3] == 429


def test_changement_mot_de_passe_limite(client, user):
    email, password, _ = user
    login(client, email, password)
    codes = [client.post("/settings/change-password", data={
        "current_password": "faux", "new_password": "xxxxxxxxxx", "confirm_password": "xxxxxxxxxx",
    }).status_code for _ in range(11)]
    assert codes[0] == 400
    assert codes[-1] == 429


def test_contact_limite(app_module, client, user, monkeypatch):
    monkeypatch.setattr(app_module, "send_contact_message", lambda *a, **k: True)
    email, password, _ = user
    login(client, email, password)
    form = {"email": email, "subject": "Test", "message": "Bonjour"}
    codes = [client.post("/contact", data=form).status_code for _ in range(6)]
    assert codes[:5] == [200] * 5
    assert codes[5] == 429


def test_en_tetes_de_securite(client, user):
    res = client.get("/login")
    csp = res.headers["Content-Security-Policy"]
    assert "frame-ancestors 'none'" in csp and "object-src 'none'" in csp
    # Paiement : la redirection du formulaire vers FedaPay doit etre permise
    assert "form-action 'self' https://*.fedapay.com" in csp
    assert "Permissions-Policy" in res.headers
    email, password, _ = user
    login(client, email, password)
    assert client.get("/settings").headers.get("Cache-Control") == "no-store"
    assert client.get("/api/stats").headers.get("Cache-Control") == "no-store"


def test_admin_reserve_aux_admins(app_module, client, user, monkeypatch):
    email, password, _ = user
    monkeypatch.setattr(app_module, "ADMIN_EMAILS", {"autre@example.com"})
    login(client, email, password)
    assert client.get("/admin/users").status_code == 403


@pytest.mark.parametrize("hops,attendu", [("", "6.6.6.6"), ("1", "41.207.1.2"), ("2", "6.6.6.6")])
def test_ip_client_non_falsifiable(monkeypatch, hops, attendu):
    monkeypatch.setenv("TRUSTED_PROXY_HOPS", hops)
    req = SimpleNamespace(headers={"X-Forwarded-For": "6.6.6.6, 41.207.1.2"}, remote_addr="10.0.0.1")
    assert client_ip(req) == attendu


def test_masquage_et_nettoyage():
    assert mask_email("kofi.mensah@gmail.com") == "k***@gmail.com"
    assert mask_email(None) == "***"
    assert clean_header("Sujet\r\nBcc: victime@example.com") == "Sujet Bcc: victime@example.com"

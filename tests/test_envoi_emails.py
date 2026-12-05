"""Envoi d'emails : transport Brevo (HTTPS), retour visible dans les
Reglages, page de diagnostic administrateur."""
import pytest
import requests


@pytest.fixture
def vrai_envoi(app_module):
    """La fixture `user` neutralise send_verification_email : on garde la
    vraie fonction (a demander avant `user`) pour la remettre."""
    return app_module.send_verification_email


class FakeResponse:
    def __init__(self, status, payload=None):
        self.status_code = status
        self._payload = payload or {}
        self.text = str(self._payload)

    def json(self):
        return self._payload


def _brevo(monkeypatch, app_module, status=201, payload=None):
    calls = []
    monkeypatch.setattr(app_module, "BREVO_API_KEY", "xkeysib-test")
    monkeypatch.setattr(app_module, "EMAIL_FROM", "no-reply@fishguard.me")

    def fake_post(url, json=None, headers=None, timeout=None):
        calls.append({"url": url, "json": json, "headers": headers})
        return FakeResponse(status, payload)

    monkeypatch.setattr(requests, "post", fake_post)
    return calls


def _login(client, user):
    email, password, _ = user
    res = client.post("/login", data={"email": email, "password": password})
    assert res.status_code == 302


def test_sans_configuration_aucun_envoi(app_module, monkeypatch):
    monkeypatch.setattr(app_module, "BREVO_API_KEY", None)
    monkeypatch.setattr(app_module, "SMTP_USER", None)
    ok, detail = app_module.deliver_email("a@example.com", "Sujet", "Corps")
    assert not ok and "BREVO_API_KEY" in detail


def test_brevo_envoie_par_https(app_module, monkeypatch):
    calls = _brevo(monkeypatch, app_module)
    assert app_module.email_transport() == "brevo"
    ok, _ = app_module.deliver_email("a@example.com", "Sujet\r\nBcc: x@evil.com", "Corps", reply_to="b@example.com")
    assert ok
    sent = calls[0]
    assert sent["url"] == "https://api.brevo.com/v3/smtp/email"
    assert sent["headers"]["api-key"] == "xkeysib-test"
    assert sent["json"]["sender"]["email"] == "no-reply@fishguard.me"
    assert sent["json"]["to"] == [{"email": "a@example.com"}]
    assert "\n" not in sent["json"]["subject"]
    assert sent["json"]["replyTo"] == {"email": "b@example.com"}


def test_brevo_refus_est_journalise(app_module, monkeypatch):
    _brevo(monkeypatch, app_module, status=401, payload={"message": "Key not found"})
    ok, detail = app_module.deliver_email("a@example.com", "Sujet", "Corps")
    assert not ok
    assert "401" in detail and "Key not found" in detail
    assert app_module.LAST_EMAIL_ERROR["detail"] == detail


def test_renvoi_verification_confirme_l_envoi(vrai_envoi, client, app_module, user, monkeypatch):
    monkeypatch.setattr(app_module, "send_verification_email", vrai_envoi)
    calls = _brevo(monkeypatch, app_module)
    _login(client, user)
    res = client.post("/settings/resend-verification", headers={"Origin": "http://localhost"})
    assert res.status_code == 302
    page = client.get("/settings").get_data(as_text=True)
    assert "Email envoyé à" in page
    assert "/verify-email/" in calls[0]["json"]["textContent"]
    # Le message ne s'affiche qu'une fois.
    assert "Email envoyé à" not in client.get("/settings").get_data(as_text=True)


def test_renvoi_verification_signale_l_echec(vrai_envoi, client, app_module, user, monkeypatch):
    monkeypatch.setattr(app_module, "send_verification_email", vrai_envoi)
    _brevo(monkeypatch, app_module, status=400, payload={"message": "sender not valid"})
    _login(client, user)
    client.post("/settings/resend-verification", headers={"Origin": "http://localhost"})
    assert "n'a pas pu partir" in client.get("/settings").get_data(as_text=True)


def test_renvoi_verification_sans_configuration(client, app_module, user, monkeypatch):
    monkeypatch.setattr(app_module, "BREVO_API_KEY", None)
    monkeypatch.setattr(app_module, "SMTP_USER", None)
    _login(client, user)
    client.post("/settings/resend-verification", headers={"Origin": "http://localhost"})
    assert "pas encore activé" in client.get("/settings").get_data(as_text=True)


def test_diagnostic_reserve_aux_admins(client, app_module, user, monkeypatch):
    monkeypatch.setattr(app_module, "ADMIN_EMAILS", {"chef@example.com"})
    _login(client, user)
    assert client.get("/admin/email").status_code == 403


def test_diagnostic_admin_envoie_un_test(client, app_module, user, monkeypatch):
    calls = _brevo(monkeypatch, app_module)
    monkeypatch.setattr(app_module, "ADMIN_EMAILS", {user[0].lower()})
    _login(client, user)
    page = client.get("/admin/email").get_data(as_text=True)
    assert "API Brevo" in page and "xkeysib" not in page
    page = client.post("/admin/email", headers={"Origin": "http://localhost"}).get_data(as_text=True)
    assert "Email de test envoyé" in page
    assert calls[0]["json"]["to"] == [{"email": user[0]}]

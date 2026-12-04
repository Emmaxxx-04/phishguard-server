"""Paiement en ligne des paliers entreprise (payments.py, mode simulation et FedaPay simule)."""
import random
import re
from datetime import datetime, timedelta

import pytest

import payments
from test_organizations import create_org, login, new_account, no_email  # noqa: F401


def org_row(app_module, org_id):
    conn = app_module.get_db()
    row = conn.execute("SELECT * FROM organizations WHERE id = ?", (org_id,)).fetchone()
    conn.close()
    return row


def start_payment(client, org_id, palier="silure", mois=1):
    res = client.post(f"/entreprise/{org_id}/abonnement/payer", data={"palier": palier, "mois": str(mois)})
    assert res.status_code == 302, res.data
    return res.headers["Location"]


def test_paliers_cliquables_sur_la_page_entreprise(client, user, no_email):
    login(client, *user[:2])
    page = client.get("/entreprise").get_data(as_text=True)
    assert 'href="/entreprise?palier=silure#creer"' in page
    assert 'href="/entreprise?palier=caviar#creer"' in page
    assert "Demander un devis" in page and "Commencer gratuitement" in page


def test_choisir_un_palier_cree_l_espace_puis_mene_au_paiement(client, user, no_email):
    login(client, *user[:2])
    page = client.get("/entreprise?palier=caviar").get_data(as_text=True)
    assert 'name="palier" value="caviar"' in page and "Créer l'espace et payer" in page
    res = client.post("/entreprise/creer", data={"name": "IMF Test", "palier": "caviar"})
    assert "/abonnement/payer?palier=caviar" in res.headers["Location"]
    page = client.get(res.headers["Location"]).get_data(as_text=True)
    assert "150 000 FCFA" in page and "Mode test" in page and "Flooz" in page
    # Deja membre d'une organisation : le bouton mene directement au paiement
    res = client.get("/entreprise?palier=silure")
    assert "/abonnement/payer?palier=silure" in res.headers["Location"]


def test_paiement_simule_active_le_palier_pour_la_duree_payee(client, user, app_module, no_email):
    login(client, *user[:2])
    org_id = create_org(client)
    sim = start_payment(client, org_id, "silure", 3)
    assert "/paiement/simulation/" in sim
    assert "75 000 FCFA" in client.get(sim).get_data(as_text=True)
    ret = client.post(sim, data={"action": "payer"}).headers["Location"]
    res = client.get(ret)
    assert "paiement=approved" in res.headers["Location"]
    assert "Paiement reçu" in client.get(res.headers["Location"]).get_data(as_text=True)
    org = org_row(app_module, org_id)
    assert org["plan"] == "silure"
    expires = datetime.strptime(org["plan_expires_at"], "%Y-%m-%d %H:%M:%S")
    assert timedelta(days=89) < expires - datetime.now() <= timedelta(days=90)
    # Rejouer le retour ne prolonge pas deux fois
    client.get(ret)
    assert org_row(app_module, org_id)["plan_expires_at"] == org["plan_expires_at"]
    # Renouveler le meme palier prolonge a partir de l'echeance
    sim = start_payment(client, org_id, "silure", 1)
    client.get(client.post(sim, data={"action": "payer"}).headers["Location"])
    new_exp = datetime.strptime(org_row(app_module, org_id)["plan_expires_at"], "%Y-%m-%d %H:%M:%S")
    assert new_exp - expires == timedelta(days=30)
    page = client.get(f"/entreprise/{org_id}?onglet=abonnement").get_data(as_text=True)
    assert "Historique des paiements" in page and "Prolonger" in page


def test_paiement_annule_ne_change_rien(client, user, app_module, no_email):
    login(client, *user[:2])
    org_id = create_org(client)
    sim = start_payment(client, org_id)
    res = client.get(client.post(sim, data={"action": "annuler"}).headers["Location"])
    assert "paiement=canceled" in res.headers["Location"]
    assert org_row(app_module, org_id)["plan"] == "corail"


def test_le_retour_ne_croit_pas_les_parametres_de_l_url(client, user, app_module, no_email):
    login(client, *user[:2])
    org_id = create_org(client)
    sim = start_payment(client, org_id)
    reference = sim.rsplit("/", 1)[-1]
    res = client.get(f"/paiement/retour/{reference}?status=approved&id=123")
    assert "paiement=pending" in res.headers["Location"]
    assert org_row(app_module, org_id)["plan"] == "corail"


def test_seul_un_administrateur_paie(client, user, app_module, no_email):
    member = new_account(client, app_module)
    login(client, *user[:2])
    org_id = create_org(client)
    res = client.post(f"/entreprise/{org_id}/membres/inviter", data={"email": member[0], "role": "member"})
    link = re.search(r"/entreprise/invitation/[\w-]+", res.get_data(as_text=True)).group(0)
    sim = start_payment(client, org_id)
    client.get("/logout")
    login(client, *member)
    client.get(link)
    assert client.get(f"/entreprise/{org_id}/abonnement/payer?palier=silure").status_code == 403
    assert client.post(f"/entreprise/{org_id}/abonnement/payer", data={"palier": "silure", "mois": "1"}).status_code == 403
    assert "Passer à Silure" not in client.get(f"/entreprise/{org_id}?onglet=abonnement").get_data(as_text=True)
    client.get("/logout")
    # Un inconnu ne peut pas valider la simulation d'une autre organisation
    login(client, *new_account(client, app_module))
    assert client.post(sim, data={"action": "payer"}).status_code == 404


def test_palier_et_duree_invalides(client, user, no_email):
    login(client, *user[:2])
    org_id = create_org(client)
    res = client.post(f"/entreprise/{org_id}/abonnement/payer", data={"palier": "enterprise", "mois": "1"})
    assert "onglet=abonnement" in res.headers["Location"]
    assert client.post(f"/entreprise/{org_id}/abonnement/payer", data={"palier": "silure", "mois": "7"}).status_code == 400


def test_palier_expire_repasse_sur_corail(client, user, app_module, no_email):
    login(client, *user[:2])
    org_id = create_org(client)
    old = (datetime.now() - timedelta(days=payments.GRACE_DAYS + 1)).strftime("%Y-%m-%d %H:%M:%S")
    conn = app_module.get_db()
    conn.execute("UPDATE organizations SET plan = 'caviar', plan_expires_at = ? WHERE id = ?", (old, org_id))
    conn.commit()
    conn.close()
    assert client.get(f"/entreprise/{org_id}").status_code == 200
    assert org_row(app_module, org_id)["plan"] == "corail"


# ---------------------------------------------------------------------------
# FedaPay (API simulee)
# ---------------------------------------------------------------------------
class FakeResponse:
    def __init__(self, status, payload):
        self.status_code, self._payload = status, payload

    def json(self):
        return self._payload


@pytest.fixture
def fedapay(monkeypatch):
    tx = random.randint(10**8, 10**9)
    calls, state = [], {"status": "pending", "amount": 25000, "tx": tx}

    def fake_request(method, url, json=None, timeout=None, headers=None):
        calls.append((method, url, json, headers))
        if method == "POST" and url.endswith("/v1/transactions"):
            return FakeResponse(200, {"v1/transaction": {"id": tx, "status": "pending"}})
        if url.endswith(f"/v1/transactions/{tx}/token"):
            return FakeResponse(200, {"token": "tok", "url": "https://process.fedapay.com/tok"})
        if method == "GET" and url.endswith(f"/v1/transactions/{tx}"):
            return FakeResponse(200, {"v1/transaction": {"id": tx, "status": state["status"], "amount": state["amount"]}})
        return FakeResponse(404, {})

    monkeypatch.setattr(payments.requests, "request", fake_request)
    return calls, state


def test_fedapay_aller_retour(client, user, app_module, no_email, fedapay, monkeypatch):
    calls, state = fedapay
    monkeypatch.setitem(app_module.app.config, "PAYMENT_PROVIDER", payments.FedaPayProvider("sk_sandbox_x", "sandbox"))
    login(client, *user[:2])
    org_id = create_org(client)
    assert start_payment(client, org_id) == "https://process.fedapay.com/tok"
    method, url, body, headers = calls[0]
    assert url == "https://sandbox-api.fedapay.com/v1/transactions"
    assert body["amount"] == 25000 and body["currency"] == {"iso": "XOF"}
    assert headers["Authorization"] == "Bearer sk_sandbox_x"
    assert "/paiement/retour/" in body["callback_url"]

    # Webhook avant paiement : rien ne change
    assert client.post("/paiement/webhook", json={"entity": {"id": state["tx"], "status": "approved"}}).status_code == 200
    assert org_row(app_module, org_id)["plan"] == "corail"
    # Paiement confirme chez FedaPay : le webhook active le palier
    state["status"] = "approved"
    client.post("/paiement/webhook", json={"name": "transaction.approved", "entity": {"id": state["tx"]}})
    assert org_row(app_module, org_id)["plan"] == "silure"


def test_fedapay_montant_different_refuse(client, user, app_module, no_email, fedapay, monkeypatch):
    calls, state = fedapay
    monkeypatch.setitem(app_module.app.config, "PAYMENT_PROVIDER", payments.FedaPayProvider("sk_sandbox_x", "sandbox"))
    login(client, *user[:2])
    org_id = create_org(client)
    start_payment(client, org_id)
    conn = app_module.get_db()
    ref = conn.execute("SELECT reference FROM payments WHERE org_id = ?", (org_id,)).fetchone()["reference"]
    conn.close()
    state.update(status="approved", amount=100)
    assert "paiement=amount_mismatch" in client.get(f"/paiement/retour/{ref}").headers["Location"]
    assert org_row(app_module, org_id)["plan"] == "corail"


def test_sans_cle_en_production_pas_de_paiement_simule():
    assert payments.build_provider({}, is_production=True) is None
    assert isinstance(payments.build_provider({}, is_production=False), payments.SimulatedProvider)
    p = payments.build_provider({"FEDAPAY_SECRET_KEY": "sk_live_x", "FEDAPAY_ENV": "live"}, is_production=True)
    assert p.base == "https://api.fedapay.com" and not p.is_test

"""Signalement communautaire et liste noire locale."""
import uuid

import pytest

import signalements as sg


# --------------------------------------------------------------------------
# Normalisation (sans base de donnees)
# --------------------------------------------------------------------------
def test_lien_ramene_au_domaine():
    assert sg.normaliser_lien("https://www.Flooz-Verif.xyz/login?x=1")[0] == "flooz-verif.xyz"
    assert sg.normaliser_lien("flooz-verif.xyz")[0] == "flooz-verif.xyz"


def test_lien_partage_garde_le_chemin():
    # Un raccourci ou un grand site ne part jamais en liste noire en entier.
    assert sg.normaliser_lien("https://bit.ly/mtn-26ans")[0] == "bit.ly/mtn-26ans"
    assert sg.normaliser_lien("https://docs.google.com/forms/d/abc/")[0] == "docs.google.com/forms/d/abc"
    assert sg.normaliser_lien("https://google.com") is None
    assert sg.normaliser_lien("https://bit.ly/") is None
    assert sg.normaliser_lien("javascript:alert(1)") is None
    assert sg.normaliser_lien("pas un lien") is None


def test_numeros():
    assert sg.normaliser_numero("90 12 34 56")[0] == "+22890123456"
    assert sg.normaliser_numero("+228 90.12.34.56")[0] == "+22890123456"
    assert sg.normaliser_numero("0022890123456")[0] == "+22890123456"
    assert sg.normaliser_numero("+229 61 23 45 67")[0] == "+22961234567"
    # Numeros courts officiels, numeros incomplets, texte : refuses
    for invalide in ("1010", "*145#", "9012345", "+228 90 12 34", "appelle-moi"):
        assert sg.normaliser_numero(invalide) is None
    assert sg.masquer_numero("+22890123456") == "+228 90 •• •• 56"


def test_elements_du_message_ignore_les_montants():
    texte = "Gagnez 10 000 000 FCFA ! Appelez le 91.23.45.67 ou allez sur http://cadeau-mtn.top/x"
    elements = {(t, v) for t, v, _, _ in sg.elements_du_message(texte)}
    assert elements == {("numero", "+22891234567"), ("lien", "cadeau-mtn.top")}


def test_empreinte_resiste_aux_variantes_et_masque_les_chiffres():
    a = "Cher client, votre compte Flooz sera bloqué. Envoyez le code au 90 12 34 56 : http://a.xyz"
    b = "cher CLIENT votre compte flooz sera bloque ! envoyez le code au 99 88 77 66 : http://b.top"
    ea, apercu = sg.empreinte_message(a)
    assert ea == sg.empreinte_message(b)[0]
    assert not any(c.isdigit() for c in apercu)
    assert sg.empreinte_message("Salut, ça va ?") is None


# --------------------------------------------------------------------------
# Routes
# --------------------------------------------------------------------------
def nouveau_compte(client, app_module):
    email = f"sig-{uuid.uuid4().hex[:10]}@example.com"
    res = client.post("/register", data={"email": email, "password": "motdepasse-solide",
                                         "display_name": "Sig", "accept_terms": "1"})
    assert res.status_code == 302, res.data
    client.get("/logout")
    conn = app_module.get_db()
    row = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
    key, _ = app_module.create_user_key(conn, row["id"], "Cle de test")
    conn.commit()
    conn.close()
    return {"email": email, "id": row["id"], "key": key}


@pytest.fixture
def comptes(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module, "send_verification_email", lambda *a, **k: None)
    return [nouveau_compte(client, app_module) for _ in range(3)]


def signaler(client, compte, type_, valeur, **extra):
    return client.post("/api/signalements", json=dict(type=type_, valeur=valeur, **extra),
                       headers={"X-API-Key": compte["key"]})


def analyser(client, compte, texte, channel="message-check", sender="message-colle"):
    res = client.post("/api/analyze", json={"text": texte, "channel": channel, "sender": sender},
                      headers={"X-API-Key": compte["key"]})
    assert res.status_code == 200
    return res.get_json()


def test_signalement_exige_un_compte(client):
    res = client.post("/api/signalements", json={"type": "lien", "valeur": "http://x-arnaque.xyz"})
    assert res.status_code == 401


def test_saisie_invalide(client, comptes):
    assert signaler(client, comptes[0], "lien", "https://google.com").status_code == 400
    assert signaler(client, comptes[0], "numero", "1010").status_code == 400
    assert signaler(client, comptes[0], "virus", "x").status_code == 400
    assert signaler(client, comptes[0], "message", "ok").status_code == 400


def test_trois_comptes_confirment_un_lien(client, comptes):
    domaine = f"tmoney-{uuid.uuid4().hex[:8]}.xyz"
    lien = f"http://{domaine}/connexion"

    # Avant : un seul signalement, et le meme compte qui insiste, ne changent rien.
    r = signaler(client, comptes[0], "lien", lien, categorie="mobile_money").get_json()
    assert r["fiches"][0] == {"type": "lien", "affichage": domaine, "signalements": 1, "seuil": 3,
                              "statut": "en_attente", "deja_signale": False}
    r = signaler(client, comptes[0], "lien", f"https://www.{domaine}").get_json()
    assert r["fiches"][0]["signalements"] == 1 and r["fiches"][0]["deja_signale"]
    signaler(client, comptes[1], "lien", lien)
    assert analyser(client, comptes[0], lien, channel="url-check")["community"] == []

    # Troisieme compte different : la fiche est confirmee.
    r = signaler(client, comptes[2], "lien", lien).get_json()
    assert r["fiches"][0]["statut"] == "confirme"

    res = analyser(client, comptes[0], f"https://{domaine}/autre-page", channel="url-check")
    assert res["label"] == "PHISHING"
    assert res["community"][0]["signalements"] == 3
    assert res["reasons"][0].startswith("Signalé par la communauté")


def test_message_signale_marque_liens_numeros_et_surligne(client, comptes):
    numero = "9" + uuid.uuid4().int.__str__()[:7]
    sms = (f"Bonjour, ici le service client. Votre colis est bloqué en douane, payez les frais "
           f"par Flooz au {numero[:2]} {numero[2:4]} {numero[4:6]} {numero[6:]} pour le recevoir.")
    for c in comptes:
        r = signaler(client, c, "message", sms, categorie="faux_site").get_json()
    types = {f["type"]: f for f in r["fiches"]}
    assert set(types) == {"message", "numero"}
    assert types["numero"]["affichage"].count("•") == 4  # masque pour le signaleur aussi
    assert all(f["statut"] == "confirme" for f in r["fiches"])

    # Une autre arnaque qui reutilise le meme numero est reconnue et surlignee.
    autre = f"Felicitations, vous avez gagne 50 000 F ! Rappelez vite le +228{numero} pour encaisser."
    res = analyser(client, comptes[0], autre)
    assert res["label"] == "PHISHING"
    assert res["indicators"][0]["key"] == "community"
    assert [s["t"] for s in res["segments"] if s["k"] == "community"] == [f"+228{numero}"]

    # Le meme numero en expediteur (SMS lu par l'appli mobile) est reconnu.
    res = analyser(client, comptes[0], "Salut, rappelle-moi stp", channel="sms", sender=f"+228{numero}")
    assert res["community"] and res["community"][0]["type"] == "numero"


def test_rejet_par_la_moderation(client, comptes, app_module, monkeypatch):
    domaine = f"faux-positif-{uuid.uuid4().hex[:8]}.com"
    signaler(client, comptes[0], "lien", domaine)
    conn = app_module.get_db()
    entry_id = conn.execute("SELECT id FROM blacklist_entries WHERE value = ?", (domaine,)).fetchone()["id"]
    conn.close()

    # Un compte ordinaire ne voit pas la moderation.
    client.post("/login", data={"email": comptes[0]["email"], "password": "motdepasse-solide"})
    assert client.get("/admin/signalements").status_code == 404
    monkeypatch.setattr(app_module, "ADMIN_EMAILS", {comptes[0]["email"]})
    page = client.get("/admin/signalements")
    assert page.status_code == 200 and domaine.encode() in page.data
    assert client.post(f"/admin/signalements/{entry_id}/rejeter",
                       headers={"Origin": "https://evil.example"}).status_code == 403
    assert client.post(f"/admin/signalements/{entry_id}/rejeter").status_code == 302
    client.get("/logout")

    # Rejetee : meme avec 3 comptes, elle ne passe pas en liste noire, et le
    # signaleur voit "en attente" (on ne lui dit pas comment contourner).
    signaler(client, comptes[1], "lien", domaine)
    r = signaler(client, comptes[2], "lien", domaine).get_json()
    assert r["fiches"][0]["statut"] == "en_attente"
    assert analyser(client, comptes[0], f"http://{domaine}", channel="url-check")["community"] == []


def test_page_publique_masque_les_numeros(client, comptes):
    numero = "7" + uuid.uuid4().int.__str__()[:7]
    for c in comptes:
        signaler(client, c, "numero", numero)
    page = client.get("/signaler").get_data(as_text=True)
    assert f"+228 {numero[:2]} •• •• {numero[6:]}" in page
    assert numero not in page.replace(" ", "")


def test_liste_noire_pour_l_appli(client, comptes):
    numero = "9" + uuid.uuid4().int.__str__()[:7]
    for c in comptes:
        signaler(client, c, "numero", numero)
    assert client.get("/api/liste-noire").status_code == 401
    data = client.get("/api/liste-noire?type=numero", headers={"X-API-Key": comptes[0]["key"]}).get_json()
    entree = next(e for e in data["elements"] if e["valeur"] == f"+228{numero}")
    assert {"type": "numero", "valeur": f"+228{numero}", "signalements": 3}.items() <= entree.items()


def test_mes_signalements_pour_l_appli(client, comptes):
    numero = "9" + uuid.uuid4().int.__str__()[:7]
    assert client.get("/api/signalements/mine").status_code == 401
    signaler(client, comptes[0], "numero", numero, categorie="faux_transfert")
    data = client.get("/api/signalements/mine", headers={"X-API-Key": comptes[0]["key"]}).get_json()
    fiche = data["elements"][0]
    assert fiche["statut"] == "en_attente" and fiche["signalements"] == 1
    assert fiche["affichage"].replace(" ", "") == f"+228{numero}"
    assert fiche["categorie"] == "faux_transfert" and data["seuil"] == 3
    for c in comptes[1:]:
        signaler(client, c, "numero", numero)
    data = client.get("/api/signalements/mine", headers={"X-API-Key": comptes[0]["key"]}).get_json()
    assert data["elements"][0]["statut"] == "confirme"
    # Chaque compte ne voit que ses propres signalements
    nouveau = signaler(client, comptes[0], "lien", f"http://flooz-{uuid.uuid4().hex[:8]}.xyz")
    assert nouveau.status_code == 200
    autre = client.get("/api/signalements/mine", headers={"X-API-Key": comptes[1]["key"]}).get_json()
    assert len(autre["elements"]) == 1


def test_export_et_suppression_du_compte(client, comptes, app_module):
    domaine = f"supprime-{uuid.uuid4().hex[:8]}.top"
    signaler(client, comptes[0], "lien", domaine)
    client.post("/login", data={"email": comptes[0]["email"], "password": "motdepasse-solide"})
    import legal
    conn = app_module.get_db()
    export = legal.export_user_data(conn, comptes[0]["id"])
    assert export["signalements_liste_noire"][0]["element"] == domaine
    legal.delete_user_account(conn, comptes[0]["id"])
    reste = conn.execute("SELECT COUNT(*) c FROM blacklist_reports WHERE user_id = ?", (comptes[0]["id"],)).fetchone()
    conn.close()
    assert reste["c"] == 0


def test_limite_de_debit(client, comptes, app_module, monkeypatch):
    monkeypatch.setattr(app_module.REPORT_LIMITER, "limit", 2)
    for _ in range(2):
        assert signaler(client, comptes[0], "lien", f"{uuid.uuid4().hex[:8]}.xyz").status_code == 200
    assert signaler(client, comptes[0], "lien", "encore-un.xyz").status_code == 429


def test_bouton_signaler_sur_les_pages_d_analyse(client):
    for page in ("/check-message", "/check-url", "/check-qr"):
        html = client.get(page).get_data(as_text=True)
        assert "signaler.js" in html and 'id="reportBox"' in html and 'href="/signaler"' in html

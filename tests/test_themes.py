"""Reglages > Theme : clair par defaut, choix garde sur le compte."""
import re


def _login(client, user):
    email, password, _ = user
    res = client.post("/login", data={"email": email, "password": password})
    assert res.status_code == 302


def test_clair_par_defaut_sans_compte(client):
    html = client.get("/").get_data(as_text=True)
    assert "var DEFAUT = 'glacier';" in html
    assert "fgTheme" in html


def test_liste_identique_serveur_et_page(client, app_module):
    html = client.get("/").get_data(as_text=True)
    ids = set(re.findall(r"\{id:'([a-z-]+)'", html))
    assert ids == app_module.THEMES


def test_choix_garde_sur_le_compte(client, user):
    _login(client, user)
    res = client.post("/settings/theme", json={"theme": "lagune"},
                      headers={"Origin": "http://localhost"})
    assert res.status_code == 200
    # Reconnexion : le theme revient avec la session.
    client.get("/logout")
    _login(client, user)
    html = client.get("/settings").get_data(as_text=True)
    assert 'valide("lagune")' in html
    assert 'id="panel-theme"' in html


def test_theme_inconnu_refuse(client, user):
    _login(client, user)
    res = client.post("/settings/theme", json={"theme": "rose-fluo"},
                      headers={"Origin": "http://localhost"})
    assert res.status_code == 400


def test_choix_exige_un_compte(client):
    res = client.post("/settings/theme", json={"theme": "clair"},
                      headers={"Origin": "http://localhost"})
    assert res.status_code in (302, 401)

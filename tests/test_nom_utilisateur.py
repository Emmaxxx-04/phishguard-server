"""Nom d'utilisateur modifiable dans Reglages > Compte & securite."""
from security import clean_display_name, DISPLAY_NAME_MAX


def login(client, email, password):
    return client.post("/login", data={"email": email, "password": password})


def nom_en_base(app_module, email):
    conn = app_module.get_db()
    row = conn.execute("SELECT display_name FROM users WHERE email = ?", (email,)).fetchone()
    conn.close()
    return row["display_name"]


def test_nettoyage_garde_accents_espaces_emojis():
    assert clean_display_name("  Émmanuel   Kossi  ") == "Émmanuel Kossi"
    assert clean_display_name("Manu 🐟") == "Manu 🐟"
    # Emoji compose (ZWJ) et drapeau garde intacts
    assert clean_display_name("👩‍💻 Afi 🇹🇬") == "👩‍💻 Afi 🇹🇬"


def test_nettoyage_retire_caracteres_invisibles_et_inversion():
    assert clean_display_name("Ma‮nu") == "Manu"
    assert clean_display_name("Ma​nu\x00") == "Manu"
    assert clean_display_name("Ma\nnu") == "Ma nu"
    assert clean_display_name("​  ") == ""


def test_changer_son_nom(app_module, client, user):
    email, password, _ = user
    login(client, email, password)
    res = client.post("/settings/change-name", data={"display_name": "  Manu 🐟  "})
    assert res.status_code == 302 and "notice=name" in res.headers["Location"]
    assert nom_en_base(app_module, email) == "Manu 🐟"
    page = client.get("/check-message").get_data(as_text=True)
    assert "Manu 🐟" in page
    # La connexion se fait toujours par email
    client.get("/logout")
    assert login(client, email, password).status_code == 302


def test_nom_vide_ou_trop_long_refuse(app_module, client, user):
    email, password, _ = user
    login(client, email, password)
    res = client.post("/settings/change-name", data={"display_name": " ​ "})
    assert res.status_code == 400
    res = client.post("/settings/change-name", data={"display_name": "a" * (DISPLAY_NAME_MAX + 1)})
    assert res.status_code == 400
    assert nom_en_base(app_module, email) == "Test"


def test_nom_html_echappe(app_module, client, user):
    email, password, _ = user
    login(client, email, password)
    client.post("/settings/change-name", data={"display_name": "<script>alert(1)</script>"})
    page = client.get("/settings").get_data(as_text=True)
    assert "<script>alert(1)</script>" not in page
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in page


def test_nouveau_nom_visible_sur_les_autres_appareils(app_module, user):
    email, password, _ = user
    telephone = app_module.app.test_client()
    ordinateur = app_module.app.test_client()
    login(telephone, email, password)
    login(ordinateur, email, password)
    ordinateur.post("/settings/change-name", data={"display_name": "Kossi"})
    assert "Kossi" in telephone.get("/check-message").get_data(as_text=True)


def test_changer_son_nom_exige_d_etre_connecte(client):
    res = client.post("/settings/change-name", data={"display_name": "Pirate"})
    assert res.status_code == 302 and "/login" in res.headers["Location"]

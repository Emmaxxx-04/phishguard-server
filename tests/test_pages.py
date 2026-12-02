"""Vitrine publique et identite visuelle commune."""


def test_visiteur_voit_la_vitrine(client):
    res = client.get("/")
    assert res.status_code == 200
    page = res.get_data(as_text=True)
    assert "Demandez à FishGuard" in page
    for nom in ("Corail", "Silure", "Caviar", "Enterprise"):
        assert nom in page
    assert "25 000 FCFA / mois" in page
    assert "/static/css/theme.css" in page
    # Les poissons sont revenus en fond (demande du 2026-12-02).
    assert "/static/js/ocean.js" in page


def test_utilisateur_connecte_voit_le_tableau_de_bord(client, user):
    email, password, _ = user
    assert client.post("/login", data={"email": email, "password": password}).status_code == 302
    page = client.get("/").get_data(as_text=True)
    assert "Demandez à FishGuard" not in page
    assert 'id="sidebar"' in page


def test_toutes_les_pages_chargent_le_theme(client):
    for path in ("/login", "/register", "/forgot-password", "/check-url", "/conditions"):
        res = client.get(path)
        assert res.status_code == 200, path
        assert "/static/css/theme.css" in res.get_data(as_text=True), path


def test_fichiers_statiques_du_theme(client):
    assert client.get("/static/css/theme.css").status_code == 200
    assert client.get("/static/js/ocean.js").status_code == 200

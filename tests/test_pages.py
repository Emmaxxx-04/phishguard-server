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


def _connecter(client, user):
    email, password, _ = user
    assert client.post("/login", data={"email": email, "password": password}).status_code == 302


def test_dashboard_et_statistiques_sont_deux_pages(client, user):
    _connecter(client, user)
    accueil = client.get("/").get_data(as_text=True)
    assert 'href="/statistiques"' in accueil
    assert 'id="analyticsSection"' not in accueil   # les graphiques sont sur Statistiques
    assert 'id="feed"' in accueil

    res = client.get("/statistiques")
    assert res.status_code == 200
    stats = res.get_data(as_text=True)
    assert 'id="analyticsSection"' in stats
    assert 'id="topSenders"' in stats
    assert 'data-days="30"' in stats
    assert 'id="feed"' not in stats


def test_statistiques_exige_une_connexion(client):
    assert client.get("/statistiques").status_code == 302


def test_analytics_filtre_par_periode(client, user, app_module):
    from datetime import datetime, timedelta
    _connecter(client, user)
    conn = app_module.get_db()
    uid = conn.execute("SELECT id FROM users WHERE email = ?", (user[0],)).fetchone()["id"]
    for jours, label in ((1, "PHISHING"), (2, "LEGITIME"), (45, "PHISHING")):
        ts = (datetime.now() - timedelta(days=jours)).strftime("%Y-%m-%d %H:%M:%S")
        conn.execute(
            "INSERT INTO analyses (channel, sender, text, score, label, reasons, timestamp, user_id) "
            "VALUES ('sms', 'Arnaqueur', 'x', 0.9, ?, '', ?, ?)", (label, ts, uid))
    conn.commit()
    conn.close()

    sept = client.get("/api/analytics?days=7").get_json()
    assert sept["days"] == 7
    assert len(sept["timeline"]) == 7
    assert sum(t["count"] for t in sept["timeline"]) == 2
    assert sept["top_senders"][0]["sender"] == "Arnaqueur"
    assert sept["top_senders"][0]["phishing"] == 1

    tout = client.get("/api/analytics").get_json()
    assert tout["days"] is None
    assert sum(t["count"] for t in tout["timeline"]) == 3
    assert client.get("/api/stats?days=30").get_json()["total"] == 2
    assert client.get("/api/stats").get_json()["total"] == 3
    # Une periode inconnue retombe sur tout l'historique.
    assert client.get("/api/stats?days=12").get_json()["total"] == 3

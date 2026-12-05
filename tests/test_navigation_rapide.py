"""Navigation rapide : connexions reutilisees, fichiers statiques gardes en
cache, pages du menu prechargees au survol."""


def test_connexion_reutilisee(app_module):
    conn = app_module.get_db()
    brute = conn._conn
    conn.close()
    conn2 = app_module.get_db()
    try:
        assert conn2._conn is brute
    finally:
        conn2.close()


def test_ecriture_non_validee_annulee_au_retour(app_module):
    conn = app_module.get_db()
    conn.execute("CREATE TEMP TABLE IF NOT EXISTS t_pool (x INT)")
    conn.commit()
    conn.execute("INSERT INTO t_pool VALUES (1)")
    conn.close()  # sans commit : doit etre annule comme avant
    conn = app_module.get_db()
    try:
        assert conn.execute("SELECT COUNT(*) AS n FROM t_pool").fetchone()["n"] == 0
    finally:
        conn.close()


def test_connexion_morte_remplacee(app_module, monkeypatch):
    conn = app_module.get_db()
    brute = conn._conn
    conn.close()
    brute.close()  # coupee par la base pendant la veille
    conn = app_module.get_db()
    try:
        assert conn._conn is not brute
        assert conn.execute("SELECT 1 AS un").fetchone()["un"] == 1
    finally:
        conn.close()


def test_verification_apres_inactivite(app_module, monkeypatch):
    conn = app_module.get_db()
    brute = conn._conn
    conn.close()
    monkeypatch.setattr(app_module, "_POOL_VERIF_APRES", -1)
    conn = app_module.get_db()
    try:
        assert conn._conn is brute  # testee par SELECT 1, toujours vivante
    finally:
        conn.close()


def test_cache_fichiers_statiques(client):
    res = client.get("/static/css/theme.css?v=20")
    assert "max-age=604800" in res.headers["Cache-Control"]
    res = client.get("/static/img/logo-marque.png")
    assert "max-age=3600" in res.headers["Cache-Control"]


def test_pages_du_menu_prechargees_sauf_deconnexion(client, user):
    email, password, _ = user
    client.post("/login", data={"email": email, "password": password})
    html = client.get("/settings").get_data(as_text=True)
    assert '<script type="speculationrules">' in html
    assert '"href_matches": "/logout"' in html
    # Les pages personnelles restent hors du cache du navigateur.
    assert client.get("/settings").headers["Cache-Control"] == "no-store"

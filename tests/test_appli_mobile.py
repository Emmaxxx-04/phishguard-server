"""Connexion de l'appli Android : email + mot de passe -> cle API dediee."""


def connexion(client, email, password, **extra):
    return client.post("/api/mobile/login", json=dict(email=email, password=password, **extra))


def test_connexion_renvoie_une_cle_utilisable(client, user):
    email, password, _ = user
    res = connexion(client, email, password, device="Téléphone de test")
    assert res.status_code == 200
    assert res.headers["Cache-Control"] == "no-store"
    key = res.get_json()["api_key"]
    me = client.get("/api/me", headers={"X-API-Key": key})
    assert me.status_code == 200
    assert me.get_json()["nom"] == "Test" and me.get_json()["email"] == email
    # Pas de session ouverte : la cle seule donne acces
    assert client.get("/api/me").status_code == 401


def test_mauvais_mot_de_passe(client, user):
    email, _, _ = user
    res = connexion(client, email, "pas-le-bon")
    assert res.status_code == 401
    assert "api_key" not in res.get_json()
    assert connexion(client, "inconnu@example.com", "x").status_code == 401
    assert client.post("/api/mobile/login", json={}).status_code == 400


def test_anti_force_brute(client, user):
    email, password, _ = user
    for _ in range(8):
        connexion(client, email, "faux")
    assert connexion(client, email, password).status_code == 429


def test_cle_nommee_et_remplacee(client, app_module, user):
    email, password, _ = user
    k1 = connexion(client, email, password, device="Tecno Spark").get_json()["api_key"]
    k2 = connexion(client, email, password, device="Tecno Spark", replaces=k1).get_json()["api_key"]
    assert client.get("/api/me", headers={"X-API-Key": k1}).status_code == 401
    assert client.get("/api/me", headers={"X-API-Key": k2}).status_code == 200
    conn = app_module.get_db()
    noms = [r["name"] for r in conn.execute(
        "SELECT k.name FROM user_api_keys k JOIN users u ON u.id = k.user_id "
        "WHERE u.email = ? AND k.revoked_at IS NULL", (email,)).fetchall()]
    conn.close()
    assert "Tecno Spark" in noms


def test_deconnexion_revoque_la_cle(client, user):
    email, password, _ = user
    key = connexion(client, email, password).get_json()["api_key"]
    assert client.post("/api/mobile/logout", headers={"X-API-Key": key}).status_code == 200
    assert client.get("/api/me", headers={"X-API-Key": key}).status_code == 401
    assert client.post("/api/mobile/logout").status_code == 401


def test_site_tiers_refuse(client, user):
    email, password, _ = user
    res = client.post("/api/mobile/login", json={"email": email, "password": password},
                      headers={"Origin": "https://site-pirate.example"})
    assert res.status_code == 403

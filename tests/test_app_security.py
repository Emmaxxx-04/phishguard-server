SITE = "http://localhost"


def login(client, email, password, **kw):
    return client.post("/login", data={"email": email, "password": password}, **kw)


def test_route_de_debug_supprimee(client):
    assert client.get("/debug/last-email").status_code == 404


def test_pas_de_redirection_ouverte_apres_connexion(client, user):
    email, password, _ = user
    res = login(client, email, password, query_string={"next": "https://pirate.example/faux-login"})
    assert res.status_code == 302
    assert "pirate.example" not in res.headers["Location"]


def test_redirection_interne_conservee(client, user):
    email, password, _ = user
    res = login(client, email, password, query_string={"next": "/settings"})
    assert res.headers["Location"].endswith("/settings")


def test_force_brute_limitee(client, user):
    email, _, _ = user
    codes = [login(client, email, "mauvais").status_code for _ in range(10)]
    assert codes[0] == 401
    assert codes[-1] == 429


def test_csrf_post_cross_site_refuse(client, user):
    email, password, _ = user
    login(client, email, password)
    res = client.post("/settings/api-keys", data={"name": "x"}, headers={"Origin": "https://pirate.example"})
    assert res.status_code == 403


def test_post_meme_origine_accepte(client, user):
    email, password, _ = user
    res = login(client, email, password, headers={"Origin": SITE})
    assert res.status_code == 302


def test_enrichissement_exige_une_authentification(client):
    assert client.post("/api/threat-intel", json={"url": "http://x.example"}).status_code == 401
    assert client.post("/api/urlscan", json={"url": "http://x.example"}).status_code == 401


def test_mot_de_passe_trop_court_refuse(client):
    res = client.post("/register", data={"email": "court@example.com", "password": "1234567"})
    assert res.status_code == 400


def test_cors_sans_credentials(client):
    res = client.options("/api/analyze", headers={
        "Origin": "https://mail.google.com",
        "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "X-API-Key, Content-Type",
    })
    assert res.headers.get("Access-Control-Allow-Origin") in ("*", "https://mail.google.com")
    assert "Access-Control-Allow-Credentials" not in res.headers
    res = client.get("/api/my-key", headers={"Origin": "https://pirate.example"})
    assert "Access-Control-Allow-Origin" not in res.headers


def test_en_tetes_de_securite(client):
    res = client.get("/login")
    assert res.headers["X-Frame-Options"] == "DENY"
    assert res.headers["X-Content-Type-Options"] == "nosniff"


def test_texte_des_pages_visitees_jamais_stocke(client, user, app_module):
    _, _, api_key = user
    secret = "Solde du compte: 1 250 000 FCFA - message prive de Kossi"
    res = client.post("/api/analyze-page", headers={"X-API-Key": api_key}, json={
        "url": "https://banque.example/compte",
        "visible_text": secret,
        "has_password_field": False, "has_otp_field": False, "has_phone_field": False,
    })
    assert res.status_code == 200
    body = res.get_json()
    assert secret not in (body.get("text") or "")
    conn = app_module.get_db()
    row = conn.execute("SELECT text FROM analyses WHERE id = ?", (body["id"],)).fetchone()
    conn.close()
    assert secret not in row["text"]
    assert row["text"] == "https://banque.example/compte"


def test_cle_api_valide_acceptee(client, user):
    _, _, api_key = user
    res = client.post("/api/analyze", headers={"X-API-Key": api_key},
                      json={"text": "Bonjour, rendez-vous demain.", "channel": "sms"})
    assert res.status_code == 200


def _analyze_page(client, api_key, **payload):
    res = client.post("/api/analyze-page", headers={"X-API-Key": api_key}, json=payload)
    assert res.status_code == 200, res.data
    return res.get_json()


def test_page_v11_signaux_sans_texte(client, user, app_module):
    _, _, api_key = user
    body = _analyze_page(client, api_key, url="https://tmoney-verif-compte.xyz/login?token=SECRET123",
                         signals=["otp_field", "password_field", "credential_request", "mobile_money"])
    assert body["label"] == "PHISHING"
    conn = app_module.get_db()
    row = conn.execute("SELECT text FROM analyses WHERE id = ?", (body["id"],)).fetchone()
    conn.close()
    # Les parametres de l'URL (jetons...) ne sont jamais conserves
    assert row["text"] == "https://tmoney-verif-compte.xyz/login"


def test_page_legitime_avec_formulaire_reste_calme(client, user):
    _, _, api_key = user
    body = _analyze_page(client, api_key, url="https://banque-exemple.tg/connexion",
                         signals=["password_field", "phone_field"])
    assert body["label"] == "LEGITIME"


def test_signaux_inconnus_ignores(client, user):
    _, _, api_key = user
    body = _analyze_page(client, api_key, url="https://site-exemple.tg/", signals=["<script>", "x" * 500])
    assert body["label"] == "LEGITIME"

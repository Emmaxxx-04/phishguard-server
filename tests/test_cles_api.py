"""Cles API personnelles : stockees hachees, montrees une seule fois,
revocables, et migration des anciennes cles en clair."""
import re
import secrets
import uuid

from security import hash_token

EXT_ORIGIN = "chrome-extension://abcdefghijklmnopabcdefghijklmnop"


def login(client, email, password):
    return client.post("/login", data={"email": email, "password": password})


def analyze(client, key):
    return client.post("/api/analyze", json={"text": "bonjour", "channel": "sms"},
                       headers={"X-API-Key": key})


def test_aucune_cle_en_clair_en_base(client, app_module, user):
    email, _, key = user
    conn = app_module.get_db()
    u = conn.execute("SELECT id, api_key FROM users WHERE email = ?", (email,)).fetchone()
    rows = conn.execute("SELECT key_hash, key_prefix FROM user_api_keys WHERE user_id = ?", (u["id"],)).fetchall()
    conn.close()
    assert u["api_key"] is None
    assert rows[0]["key_hash"] == hash_token(key)
    assert rows[0]["key_prefix"] == key[:8]
    assert key not in repr([dict(r) for r in rows])


def test_inscription_ne_cree_pas_de_cle(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module, "send_verification_email", lambda *a, **k: None)
    email = f"k-{uuid.uuid4().hex[:8]}@example.com"
    client.post("/register", data={"email": email, "password": "motdepasse-solide", "accept_terms": "1"})
    conn = app_module.get_db()
    n = conn.execute("SELECT COUNT(*) c FROM user_api_keys k JOIN users u ON u.id = k.user_id "
                     "WHERE u.email = ?", (email,)).fetchone()["c"]
    conn.close()
    assert n == 0


def test_creation_depuis_reglages_affichee_une_fois(client, user):
    email, password, _ = user
    login(client, email, password)
    res = client.post("/settings/api-keys", data={"name": "Mon téléphone"})
    assert res.status_code == 200
    html = res.get_data(as_text=True)
    assert res.headers["Cache-Control"] == "no-store"
    new_key = re.search(r'id="newApiKey">([a-f0-9]{48})<', html).group(1)
    assert analyze(client.application.test_client(), new_key).status_code == 200
    # La page Reglages ne peut plus la montrer ensuite
    page = client.get("/settings").get_data(as_text=True)
    assert new_key not in page
    assert new_key[:8] in page and "Mon téléphone" in page


def test_revocation(client, app_module, user):
    email, password, key = user
    other = app_module.app.test_client()
    assert analyze(other, key).status_code == 200
    login(client, email, password)
    conn = app_module.get_db()
    key_id = conn.execute("SELECT id FROM user_api_keys WHERE key_hash = ?", (hash_token(key),)).fetchone()["id"]
    conn.close()
    res = client.post(f"/settings/api-keys/{key_id}/revoke")
    assert res.status_code == 302
    assert analyze(other, key).status_code == 401


def test_revoquer_la_cle_d_un_autre_est_impossible(client, app_module, user, monkeypatch):
    _, _, key = user
    conn = app_module.get_db()
    key_id = conn.execute("SELECT id FROM user_api_keys WHERE key_hash = ?", (hash_token(key),)).fetchone()["id"]
    conn.close()
    monkeypatch.setattr(app_module, "send_verification_email", lambda *a, **k: None)
    email2 = f"k-{uuid.uuid4().hex[:8]}@example.com"
    client.post("/register", data={"email": email2, "password": "motdepasse-solide", "accept_terms": "1"})
    assert client.post(f"/settings/api-keys/{key_id}/revoke").status_code == 404
    assert analyze(app_module.app.test_client(), key).status_code == 200


def test_connexion_extension_et_rotation(client, user):
    email, password, _ = user
    login(client, email, password)
    res = client.post("/api/extension/connect", json={"name": "Chrome"}, headers={"Origin": EXT_ORIGIN})
    assert res.status_code == 200
    first = res.get_json()["api_key"]
    assert res.headers["Cache-Control"] == "no-store"
    fresh = client.application.test_client()
    assert analyze(fresh, first).status_code == 200
    # Reconnexion : l'ancienne cle de ce navigateur est revoquee
    res = client.post("/api/extension/connect", json={"replaces": first}, headers={"Origin": EXT_ORIGIN})
    second = res.get_json()["api_key"]
    assert second != first
    assert analyze(fresh, first).status_code == 401
    assert analyze(fresh, second).status_code == 200


def test_connexion_extension_refusee_depuis_un_site_tiers(client, user):
    email, password, _ = user
    login(client, email, password)
    res = client.post("/api/extension/connect", json={}, headers={"Origin": "https://pirate.example"})
    assert res.status_code == 403


def test_connexion_extension_exige_une_session(client):
    res = client.post("/api/extension/connect", json={}, headers={"Origin": EXT_ORIGIN})
    assert res.status_code == 401


def test_ids_d_extension_restreints(client, user, monkeypatch):
    monkeypatch.setenv("EXTENSION_IDS", "idofficiel")
    email, password, _ = user
    login(client, email, password)
    assert client.post("/api/extension/connect", json={}, headers={"Origin": EXT_ORIGIN}).status_code == 403
    assert client.post("/api/extension/connect", json={},
                       headers={"Origin": "chrome-extension://idofficiel"}).status_code == 200


def test_ancienne_extension_recoit_une_nouvelle_cle(client, user):
    email, password, _ = user
    login(client, email, password)
    res = client.get("/api/my-key", headers={"Sec-Fetch-Mode": "cors"})
    assert res.status_code == 200
    assert re.fullmatch(r"[a-f0-9]{48}", res.get_json()["api_key"])
    # Une navigation declenchee par un site tiers ne cree pas de cle
    assert client.get("/api/my-key", headers={"Sec-Fetch-Mode": "navigate"}).status_code == 403


def test_rotation_par_cle(client, user):
    _, _, key = user
    res = client.post("/api/keys/rotate", headers={"X-API-Key": key})
    assert res.status_code == 200
    new_key = res.get_json()["api_key"]
    assert analyze(client, key).status_code == 401
    assert analyze(client, new_key).status_code == 200
    assert client.post("/api/keys/rotate", headers={"X-API-Key": key}).status_code == 401


def test_migration_des_cles_en_clair(client, app_module, user):
    """Une base d'avant cette version : la cle en clair de users.api_key
    continue de marcher apres migration, mais disparait de la table."""
    email, _, _ = user
    legacy = secrets.token_hex(24)
    conn = app_module.get_db()
    conn.execute("UPDATE users SET api_key = ? WHERE email = ?", (legacy, email))
    conn.commit()
    app_module.init_db()
    row = conn.execute("SELECT api_key FROM users WHERE email = ?", (email,)).fetchone()
    names = [r["name"] for r in conn.execute(
        "SELECT k.name FROM user_api_keys k JOIN users u ON u.id = k.user_id WHERE u.email = ?", (email,)).fetchall()]
    conn.close()
    assert row["api_key"] is None
    assert any(n.startswith("Clé principale") for n in names)
    assert analyze(client, legacy).status_code == 200
    app_module.init_db()  # idempotent


def test_export_liste_les_cles_sans_secret(client, user):
    email, password, key = user
    login(client, email, password)
    res = client.get("/settings/mes-donnees/export")
    assert res.status_code == 200
    body = res.get_data(as_text=True)
    assert key not in body and hash_token(key) not in body
    assert key[:8] in body

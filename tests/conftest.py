import os
import sys
import uuid

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

# Les tests exigent une base Postgres jetable (voir README, section Tests).
os.environ.setdefault("DATABASE_URL", "postgresql://postgres@localhost:5432/fishguard_test")
os.environ.setdefault("SECRET_KEY", "cle-de-test-uniquement")
os.environ.pop("RENDER", None)


@pytest.fixture(scope="session")
def app_module():
    import app as app_module
    app_module.app.config["TESTING"] = True
    return app_module


@pytest.fixture
def client(app_module):
    for limiter in app_module.ALL_LIMITERS:
        limiter.reset()
    return app_module.app.test_client()


@pytest.fixture
def user(client, app_module, monkeypatch):
    """Cree un compte et renvoie (email, mot_de_passe, cle_api)."""
    monkeypatch.setattr(app_module, "send_verification_email", lambda *a, **k: None)
    email = f"test-{uuid.uuid4().hex[:10]}@example.com"
    password = "motdepasse-solide"
    res = client.post("/register", data={"email": email, "password": password, "display_name": "Test", "accept_terms": "1"})
    assert res.status_code == 302, res.data
    conn = app_module.get_db()
    row = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
    api_key, _ = app_module.create_user_key(conn, row["id"], "Cle de test")
    conn.commit()
    conn.close()
    client.get("/logout")
    return email, password, api_key

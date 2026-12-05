"""Score de vigilance (vigilance.py) : points, niveaux, classement par equipe."""
import uuid
from datetime import datetime

import pytest

import vigilance as vg


def test_niveaux():
    assert vg.niveau(0)["nom"] == "Débutant"
    n = vg.niveau(125)
    assert n["nom"] == "Attentif" and n["suivant"] == 200 and n["progression"] == 50
    assert vg.niveau(5000) == {"nom": "Sentinelle", "seuil": 1000, "suivant": None, "suivant_nom": None, "progression": 100}


@pytest.fixture
def nouveau(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module, "send_verification_email", lambda *a, **k: None)

    def creer(nom="Vig"):
        email = f"vig-{uuid.uuid4().hex[:10]}@example.com"
        client.post("/register", data={"email": email, "password": "motdepasse-solide",
                                       "display_name": nom, "accept_terms": "1"})
        client.get("/logout")
        conn = app_module.get_db()
        uid = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()["id"]
        key, _ = app_module.create_user_key(conn, uid, "Cle de test")
        conn.commit()
        conn.close()
        return {"id": uid, "email": email, "key": key}
    return creer


def _quiz(conn, user_id, bonnes, fausses, jour="2026-12-01"):
    for i in range(bonnes + fausses):
        conn.execute("INSERT INTO quiz_reponses (user_id, jeton, question, correcte, created_at) VALUES (?, ?, 0, ?, ?)",
                     (user_id, uuid.uuid4().hex, i < bonnes, f"{jour} 10:00:00"))
    conn.commit()


def test_points_du_quiz_plafonnes_par_jour(app_module, nouveau):
    u = nouveau()
    conn = app_module.get_db()
    _quiz(conn, u["id"], 2, 1, "2026-12-01")      # 2x10 + 2 = 22
    _quiz(conn, u["id"], 9, 0, "2026-12-02")      # 90 -> plafond 60
    s = vg.score(conn, u["id"])
    conn.close()
    assert s["points"] == 82
    assert s["quiz"] == {"bonnes": 11, "total": 12, "points": 82, "taux": 92}
    assert s["niveau"]["nom"] == "Attentif"


def test_points_des_signalements(client, app_module, nouveau):
    u = nouveau()
    domaine = f"vig-{uuid.uuid4().hex[:8]}.top"
    res = client.post("/api/signalements", json={"type": "lien", "valeur": domaine}, headers={"X-API-Key": u["key"]})
    assert res.status_code in (200, 201)
    data = client.get("/api/vigilance", headers={"X-API-Key": u["key"]}).get_json()
    assert data["signalements"] == {"total": 1, "confirmes": 0, "points": 10}
    conn = app_module.get_db()
    conn.execute("UPDATE blacklist_entries SET status = 'confirme' WHERE value = ?", (domaine,))
    conn.commit()
    conn.close()
    assert client.get("/api/vigilance", headers={"X-API-Key": u["key"]}).get_json()["points"] == 30
    assert client.get("/api/vigilance").status_code == 401


def test_score_sur_le_tableau_de_bord(client, nouveau):
    u = nouveau()
    client.post("/login", data={"email": u["email"], "password": "motdepasse-solide"})
    html = client.get("/").get_data(as_text=True)
    assert "Ton score de vigilance" in html and "Débutant" in html
    assert "classement" in html.lower()  # « pas de classement » pour les particuliers


def test_classement_par_equipe(client, app_module, nouveau):
    chef, a, b, c = nouveau("Chef"), nouveau("Ama"), nouveau("Kofi"), nouveau("Sena")
    client.post("/login", data={"email": chef["email"], "password": "motdepasse-solide"})
    client.post("/entreprise/creer", data={"name": "Banque Test"})
    conn = app_module.get_db()
    org_id = conn.execute("SELECT org_id FROM org_members WHERE user_id = ?", (chef["id"],)).fetchone()["org_id"]
    passe = "2026-01-01 00:00:00"
    for m in (a, b, c):
        conn.execute("INSERT INTO org_members (org_id, user_id, role, joined_at) VALUES (?, ?, 'member', ?)",
                     (org_id, m["id"], passe))
    conn.execute("UPDATE org_members SET joined_at = ? WHERE user_id = ?", (passe, chef["id"]))
    conn.commit()
    _quiz(conn, a["id"], 3, 0)   # 30
    _quiz(conn, b["id"], 1, 0)   # 10
    _quiz(conn, c["id"], 2, 0)   # 20
    conn.close()

    # Seuls les administrateurs rangent les membres en equipes
    for m, equipe in ((a, "Agence Lomé"), (b, "Agence Lomé"), (c, "  Siège  ")):
        res = client.post(f"/entreprise/{org_id}/membres/{m['id']}/equipe", data={"equipe": equipe})
        assert res.status_code == 302
    conn = app_module.get_db()
    cl = vg.classement_organisation(conn, org_id)
    conn.close()
    # Egalite departagee par le nom ; « Sans equipe » toujours en dernier
    assert [(e["nom"], e["moyenne"]) for e in cl["equipes"]] == [("Agence Lomé", 20), ("Siège", 20), ("Sans équipe", 0)]
    assert cl["membres"][0]["nom"] == "Ama" and cl["membres"][0]["points"] == 30

    html = client.get(f"/entreprise/{org_id}?onglet=vigilance").get_data(as_text=True)
    assert "Classement des équipes" in html and "Agence Lomé" in html and "Siège" in html

    client.get("/logout")
    client.post("/login", data={"email": a["email"], "password": "motdepasse-solide"})
    assert client.post(f"/entreprise/{org_id}/membres/{b['id']}/equipe", data={"equipe": "X"}).status_code == 403
    # Un membre voit le classement
    assert client.get(f"/entreprise/{org_id}?onglet=vigilance").status_code == 200


def test_points_comptes_depuis_l_arrivee(app_module, nouveau):
    u = nouveau()
    conn = app_module.get_db()
    _quiz(conn, u["id"], 3, 0, "2026-11-01")
    _quiz(conn, u["id"], 1, 0, "2026-12-02")
    assert vg.score(conn, u["id"], depuis="2026-12-01 00:00:00")["points"] == 10
    conn.close()


def test_scores_groupes_identiques_au_calcul_par_membre(client, app_module, nouveau):
    """scores_organisation (2 requetes pour tous) == score() membre par membre."""
    chef, a, b = nouveau("Chef"), nouveau("A"), nouveau("B")
    client.post("/login", data={"email": chef["email"], "password": "motdepasse-solide"})
    import re
    org_id = int(re.search(r"/entreprise/(\d+)", client.post("/entreprise/creer", data={"name": "Groupe"}).headers["Location"]).group(1))
    conn = app_module.get_db()
    for m, arrivee in ((a, "2026-11-15 00:00:00"), (b, "2026-12-02 00:00:00")):
        conn.execute("INSERT INTO org_members (org_id, user_id, role, joined_at) VALUES (?, ?, 'member', ?)",
                     (org_id, m["id"], arrivee))
    conn.commit()
    for jour in ("2026-11-10", "2026-11-20", "2026-12-03"):
        _quiz(conn, a["id"], 4, 2, jour)
        _quiz(conn, b["id"], 7, 1, jour)
    score_de = vg.scores_organisation(conn, org_id)
    for m in (chef, a, b):
        arrivee = conn.execute("SELECT joined_at FROM org_members WHERE org_id = ? AND user_id = ?",
                               (org_id, m["id"])).fetchone()["joined_at"]
        assert score_de(m["id"]) == vg.score(conn, m["id"], depuis=arrivee)
    conn.close()

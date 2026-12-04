"""Mini-quiz pedagogique apres un verdict « arnaque » (quiz.py)."""
import uuid

import pytest

import quiz

FLOOZ = ("Cher client, votre compte Flooz sera bloqué sous 24h. Pour le réactiver, envoyez le code reçu "
         "par SMS au 90 12 34 56 ou connectez-vous sur http://flooz-verif.xyz/login")
ERREUR = ("Bonjour maman, je viens de t'envoyer 25 000 FCFA par erreur sur ton TMoney. SVP renvoie-moi "
          "l'argent au 96 41 22 07, c'était pour l'hôpital. Que Dieu te bénisse")
RECHARGE = ("Votre recharge de 1 000 F a été effectuée avec succès. Nouveau solde : 1 250 F. Ne partagez "
            "jamais votre code secret, même avec un agent Moov Africa.")


# --------------------------------------------------------------------------
# Construction des questions (sans base de donnees)
# --------------------------------------------------------------------------
@pytest.fixture(scope="module")
def moteur(app_module):
    return app_module.analyzer


def _verifie(questions):
    assert 2 <= len(questions) <= 3
    for q in questions:
        assert len(q["options"]) == 3 and len(set(q["options"])) == 3
        assert 0 <= q["bonne"] < 3 and q["explication"]


def test_quiz_message_flooz(moteur):
    qs = quiz.construire_quiz(moteur.analyze(FLOOZ, channel="message-check"))
    _verifie(qs)
    ruse = qs[0]
    assert ruse["options"][ruse["bonne"]] == quiz.RUSES["credentials"]
    domaine = qs[1]
    assert domaine["options"][domaine["bonne"]] == "Non : il mène à flooz-verif.xyz"


def test_quiz_passage_tire_du_message(moteur):
    qs = quiz.construire_quiz(moteur.analyze(ERREUR, channel="message-check"))
    _verifie(qs)
    passage = next(q for q in qs if q["kind"] == "passage")
    for option in passage["options"]:
        assert option.strip("« »") in ERREUR
    # Le bon reflexe porte sur le faux transfert
    assert "USSD" in qs[-1]["options"][qs[-1]["bonne"]]


def test_quiz_lien_seul(moteur):
    qs = quiz.construire_quiz(moteur.analyze("http://secure.tmoney.tg.verif-compte.xyz/login",
                                             channel="url-check", url_only=True))
    _verifie(qs)
    assert any(q["options"][q["bonne"]] == "Non : il mène à verif-compte.xyz" for q in qs)


def test_pas_de_quiz_hors_arnaque(moteur):
    assert quiz.construire_quiz(moteur.analyze(RECHARGE, channel="message-check")) == []


# --------------------------------------------------------------------------
# Routes
# --------------------------------------------------------------------------
@pytest.fixture
def compte(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module, "send_verification_email", lambda *a, **k: None)
    def nouveau():
        email = f"quiz-{uuid.uuid4().hex[:10]}@example.com"
        client.post("/register", data={"email": email, "password": "motdepasse-solide",
                                       "display_name": "Quiz", "accept_terms": "1"})
        client.get("/logout")
        conn = app_module.get_db()
        row = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
        key, _ = app_module.create_user_key(conn, row["id"], "Cle de test")
        conn.commit()
        conn.close()
        return {"id": row["id"], "key": key}
    return nouveau


def analyser(client, cle, texte, quiz_demande=True):
    res = client.post("/api/analyze", json={"text": texte, "channel": "message-check", "quiz": quiz_demande},
                      headers={"X-API-Key": cle})
    assert res.status_code == 200
    return res.get_json()


def repondre(client, cle, jeton, question, choix):
    return client.post("/api/quiz/reponse", json={"jeton": jeton, "question": question, "choix": choix},
                       headers={"X-API-Key": cle})


def test_quiz_sans_les_reponses(client, compte):
    c = compte()
    data = analyser(client, c["key"], FLOOZ)
    q = data["quiz"]
    assert 2 <= len(q["questions"]) <= 3
    assert all("bonne" not in x and "explication" not in x for x in q["questions"])
    assert "flooz-verif" not in q["jeton"]  # jeton chiffre, pas seulement signe
    # Pas de quiz si la page ne le demande pas (extension, appli) ni hors arnaque
    assert "quiz" not in analyser(client, c["key"], FLOOZ, quiz_demande=False)
    assert "quiz" not in analyser(client, c["key"], RECHARGE)


def test_correction_et_premiere_reponse_seule_comptee(client, compte, app_module):
    c = compte()
    q = analyser(client, c["key"], FLOOZ)["quiz"]
    premiere = repondre(client, c["key"], q["jeton"], 0, 0).get_json()
    assert set(premiere) == {"correcte", "bonne", "explication"}
    assert premiere["correcte"] == (premiere["bonne"] == 0)
    # Rejouer la meme question avec la bonne reponse ne change rien en base
    repondre(client, c["key"], q["jeton"], 0, premiere["bonne"])
    conn = app_module.get_db()
    rows = conn.execute("SELECT correcte FROM quiz_reponses WHERE user_id = ?", (c["id"],)).fetchall()
    conn.close()
    assert [r["correcte"] for r in rows] == [premiere["correcte"]]


def test_jeton_d_un_autre_compte_ou_invalide(client, compte):
    a, b = compte(), compte()
    q = analyser(client, a["key"], FLOOZ)["quiz"]
    assert repondre(client, b["key"], q["jeton"], 0, 0).status_code == 400
    assert repondre(client, a["key"], "faux-jeton", 0, 0).status_code == 400
    assert repondre(client, a["key"], q["jeton"], 9, 0).status_code == 400
    assert client.post("/api/quiz/reponse", json={"jeton": q["jeton"], "question": 0, "choix": 0}).status_code == 401


def test_export_et_suppression(client, compte, app_module):
    import legal
    c = compte()
    q = analyser(client, c["key"], FLOOZ)["quiz"]
    repondre(client, c["key"], q["jeton"], 0, 1)
    conn = app_module.get_db()
    assert len(legal.export_user_data(conn, c["id"])["reponses_quiz"]) == 1
    legal.delete_user_account(conn, c["id"])
    reste = conn.execute("SELECT COUNT(*) n FROM quiz_reponses WHERE user_id = ?", (c["id"],)).fetchone()
    conn.close()
    assert reste["n"] == 0


def test_quiz_sur_les_pages_d_analyse(client):
    for page in ("/check-message", "/check-url", "/check-qr"):
        html = client.get(page).get_data(as_text=True)
        assert "js/quiz.js" in html and 'id="quizBox"' in html

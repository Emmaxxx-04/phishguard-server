"""Verifier un message : verdict explique et passages surlignes."""
from analyzer import PhishingAnalyzer, normalize_text, _normalize_with_map

analyzer = PhishingAnalyzer()

FLOOZ = ("Cher client, votre compte Flooz sera bloqué sous 24h. Pour le réactiver, envoyez le code "
         "reçu par SMS au 90 12 34 56 ou connectez-vous sur http://flooz-verif.xyz/login")


def _surligne(r, key):
    return [s["t"] for s in r["segments"] if s["k"] == key]


def test_segments_redonnent_le_texte_exact():
    texte = "Félicitations 🎉 !  Gagnez 26 000 FCFA\navec MTN : bit.ly/mtn"
    r = analyzer.analyze(texte, channel="sms")
    assert "".join(s["t"] for s in r["segments"]) == texte


def test_normalisation_avec_positions_identique():
    for texte in (FLOOZ, "  Immédiatement\t\tÉCRIVEZ ", "ÇA expire 🙏 bientôt"):
        t, index = _normalize_with_map(texte)
        assert t == normalize_text(texte)
        assert len(index) == len(t)


def test_arnaque_flooz_expliquee():
    r = analyzer.analyze(FLOOZ, channel="sms")
    assert r["label"] == "PHISHING"
    cles = [i["key"] for i in r["indicators"]]
    for attendu in ("credentials", "fake_operator_number", "urgency", "link", "greeting"):
        assert attendu in cles
    # Les signes graves passent en premier
    assert r["indicators"][0]["level"] == "high"
    assert _surligne(r, "credentials") == ["envoyez le code reçu"]
    assert _surligne(r, "link") == ["http://flooz-verif.xyz/login"]
    assert "90 12 34 56" in _surligne(r, "fake_operator_number")
    assert "bloqué" in _surligne(r, "urgency")
    assert r["advice"]


def test_mot_court_pas_surligne_dans_un_autre_mot():
    # "otr" (Office Togolais des Recettes) ne doit pas surligner "votre"
    r = analyzer.analyze("La douane: votre colis est bloque, rappelez le 90 11 22 33", channel="sms")
    assert all("votre" not in t.lower() for s in r["segments"] if s["k"] for t in [s["t"]])


def test_faux_transfert_pas_confondu_avec_un_operateur():
    r = analyzer.analyze("Bonjour, je t'ai envoyé 25000 FCFA Flooz par erreur, renvoie-moi l'argent au 96 41 22 07", channel="sms")
    cles = [i["key"] for i in r["indicators"]]
    assert "wrong_transfer" in cles
    assert "fake_operator_number" not in cles


def test_message_legitime_sans_surlignage():
    r = analyzer.analyze("Votre recharge de 1 000 F a été effectuée. Ne partagez jamais votre code secret.", channel="sms")
    assert r["label"] == "LEGITIME"
    assert r["indicators"] == []
    assert all(s["k"] is None for s in r["segments"])


def test_lien_seul_sans_explication_de_message():
    r = analyzer.analyze("http://tmoney-secure-login.xyz", channel="url-check", url_only=True)
    assert "indicators" not in r


def test_page_verifier_un_message(client):
    res = client.get("/check-message")
    assert res.status_code == 200
    page = res.get_data(as_text=True)
    assert "Ce message est-il une arnaque" in page
    assert "/static/css/theme.css" in page
    assert "Content-Security-Policy" in res.headers


def test_api_renvoie_l_explication(client, user):
    email, password, _ = user
    client.post("/login", data={"email": email, "password": password})
    res = client.post("/api/analyze", json={"text": FLOOZ, "channel": "message-check", "sender": "message-colle"})
    assert res.status_code == 200
    data = res.get_json()
    assert data["label"] == "PHISHING"
    assert data["indicators"] and data["segments"] and data["advice"]
    assert data["id"]


def test_api_exige_une_connexion(client):
    assert client.post("/api/analyze", json={"text": FLOOZ}).status_code == 401

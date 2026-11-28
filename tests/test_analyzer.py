from analyzer import PhishingAnalyzer

analyzer = PhishingAnalyzer()


def test_arnaque_mobile_money_detectee():
    r = analyzer.analyze(
        "URGENT: votre compte Flooz est suspendu. Entrez votre code PIN ici: http://flooz-verif.xyz/login",
        channel="sms",
    )
    assert r["label"] == "PHISHING"
    assert r["reasons"]


def test_message_banal_legitime():
    r = analyzer.analyze("Salut, on se retrouve demain a 18h pour le match ?", channel="sms")
    assert r["label"] == "LEGITIME"


def test_typosquatting_en_mode_url_seule():
    r = analyzer.analyze("http://tmoney-secure-login.xyz", channel="url-check", url_only=True)
    assert r["label"] in ("SUSPECT", "PHISHING")

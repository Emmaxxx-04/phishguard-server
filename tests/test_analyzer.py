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


def test_accents_ne_cassent_plus_les_regles():
    r = analyzer.analyze("Votre compte sera bloqué immédiatement. Envoyez votre code PIN.", channel="sms")
    assert r["label"] == "PHISHING"


def test_faux_transfert_par_erreur():
    r = analyzer.analyze("Bonjour, je t'ai envoyé 25000 FCFA Flooz par erreur, renvoie-moi l'argent stp", channel="sms")
    assert r["label"] != "LEGITIME"


def test_conseil_de_securite_operateur_non_signale():
    r = analyzer.analyze("Do not share this OTP. The OTP for UBA Mobile Banking is 123456.", channel="sms")
    assert r["label"] == "LEGITIME"


def test_code_de_verification_recu_non_signale():
    assert analyzer.analyze("482913 is your Google verification code.", channel="sms")["label"] == "LEGITIME"


def test_faux_sondage_anniversaire():
    r = analyzer.analyze("Félicitations! MTN – Cadeau 26e anniversaire. Participez à notre sondage et gagnez 26 000 FCFA!", channel="sms")
    assert r["label"] != "LEGITIME"


def test_fausse_administration_qui_demande_de_rappeler():
    # SMS reel recu au Togo (novembre 2026), numero modifie
    r = analyzer.analyze(
        "Bonjour C'est la Direction du Cadastre de la Conservation Foncière et L'enregistrement (DCCF) "
        "Titre Fonciers veillez nous rappeller sur le 91.23.45.67 Merci!!", channel="sms")
    assert r["label"] == "PHISHING"
    assert any("administration" in x for x in r["reasons"])


def test_simple_numero_de_rappel_entre_amis_non_signale():
    assert analyzer.analyze("Salut c'est Koffi, rappelle-moi au 90 12 34 56 quand tu peux", channel="sms")["label"] == "LEGITIME"

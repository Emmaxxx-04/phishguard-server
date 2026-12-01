from urlintel import check_typosquatting, registrable_domain, subdomain_depth
from url_model import load_url_model


def test_sous_domaines_ne_sont_plus_confondus_avec_des_marques():
    # "mail" ressemblait a "gmail", "app" a "apple"
    for d in ["mail.entretengo.com", "app.danielnyc.com", "zoo.com", "gouv.sn", "rubart.de", "mail.ecobank.com"]:
        assert check_typosquatting(d) == (None, None), d


def test_typosquatting_reel_detecte():
    assert check_typosquatting("ecobamk.com")[0] == "ecobank"
    assert check_typosquatting("tmoney-secure-verif.com")[0] == "tmoney"
    assert check_typosquatting("uba-togo.com")[0] == "uba"
    assert check_typosquatting("paypa1.com")[0] == "paypal"


def test_domaine_enregistrable():
    assert registrable_domain("mail.telegraph.co.uk") == "telegraph.co.uk"
    assert registrable_domain("a.b.ecobank.com") == "ecobank.com"
    assert subdomain_depth("www.service-public.gouv.tg") == 0


def test_modele_de_domaine():
    m = load_url_model()
    assert m is not None
    assert m.score("tmoney-verif-compte.xyz") > 0.9
    assert m.score("service-public.gouv.tg") < 0.5
    assert m.score("mail.google.com") < 0.5


def test_modele_de_domaine_porte_ses_seuils():
    from url_model import load_url_model
    m = load_url_model()
    assert 0.5 < m.weak_threshold < m.strong_threshold < 1.0
    assert m.score("paypal.com-verifyaccount.center") > m.strong_threshold
    assert m.score("accounts.google.com") < m.weak_threshold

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


def test_imitations_ouest_africaines_detectees():
    from urlintel import check_typosquatting
    assert check_typosquatting("t-money-tg.com")[0] == "tmoney"
    assert check_typosquatting("t0gocom.tg")[0] == "togocom"
    assert check_typosquatting("mtn-momo-promo.com")[0] in ("mtn", "momo")
    assert check_typosquatting("cnssmoney.tg")[0] == "cnss"
    assert check_typosquatting("otr7.tg")[0] == "otr"
    assert check_typosquatting("orange-money-ci.com")[0] in ("orange", "orangemoney")


def test_mots_ordinaires_et_sites_officiels_regionaux_non_signales():
    from urlintel import check_typosquatting
    for d in ["moov-africa.bj", "orange.ci", "mtn.com.gh", "emoney-office.com", "changemoney.me",
              "mtv.fr", "sauder.ubc.ca", "orange-business.com", "app.lefrecce.it", "momo.by", "waver.com"]:
        assert check_typosquatting(d) == (None, None), d


def test_faux_sites_gouvernementaux():
    from urlintel import check_fake_government
    for d in ["min-midt-gov.net", "service-public-gouv-tg.com", "novissi.gouf.tg", "service-public.aidegouv.tg"]:
        assert check_fake_government(d), d
    for d in ["service-public.gouv.tg", "hlth.gov.bc.ca", "government.bg", "meetny-gov.webex.com", "lbshan.gbv.de"]:
        assert check_fake_government(d) is None, d


def test_faux_raccourcisseur():
    from urlintel import check_shortener_lookalike
    assert check_shortener_lookalike("bit-ely.com") == "bitly"
    assert check_shortener_lookalike("bit.ly") is None


def test_labos_de_formation_non_signales():
    from analyzer import PhishingAnalyzer
    a = PhishingAnalyzer()
    for d in ["0a8f00c6043e1c2a80d2b2a4003b0076.web-security-academy.net",
              "exploit-0a1b2c3d4e5f60718293a4b5c6d7e8f9.exploit-server.net",
              "10-10-45-12.p.thmlabs.com"]:
        assert a.analyze(f"https://{d}/", channel="url-check", url_only=True)["label"] == "LEGITIME", d
    # Un identifiant technique ne blanchit pas un nom de phishing ni un hebergeur gratuit
    assert a.analyze("https://10-10-1-1.tmoney-bonus-verif.com/", channel="url-check", url_only=True)["label"] != "LEGITIME"
    assert a.analyze("https://pub-bf39d739490746c7b11576c9babd3d5c.r2.dev/", channel="url-check", url_only=True)["label"] != "LEGITIME"

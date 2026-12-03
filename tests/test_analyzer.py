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


def test_recu_de_transfert_mobile_money_non_signale():
    r = analyzer.analyze(
        "Vous avez recu 7 500 FCFA de 97 44 12 09. Nouveau solde Flooz: 12 340 FCFA. Ref: FL2611245501.",
        channel="sms",
    )
    assert r["label"] == "LEGITIME"


def test_code_otp_qui_expire_non_signale():
    r = analyzer.analyze("Votre code de validation est 905 318. Il expire dans 5 minutes. Ne le partagez jamais.", channel="sms")
    assert r["label"] == "LEGITIME"


def test_scenario_connu_jamais_annule_par_le_modele():
    r = analyzer.analyze("Please I have sent money to this number by mistake. Please refund it back", channel="sms")
    assert r["label"] in ("SUSPECT", "PHISHING")


def test_arnaque_sms_anglaise_detectee():
    r = analyzer.analyze(
        "WINNER!! You have been selected to receive a 900 prize reward! To claim call 09061701461. Valid 12 hours only.",
        channel="sms",
    )
    assert r["label"] in ("SUSPECT", "PHISHING")


def test_explication_ml_lisible():
    r = analyzer.analyze("Envoyez votre code secret Flooz maintenant pour recevoir votre gain de 500000 FCFA", channel="sms")
    ml = [x for x in r["reasons"] if x.startswith("Modele ML")]
    assert ml and "w__" not in ml[0] and "c__" not in ml[0]


SOUVENIRS_ONEDRIVE = (
    "Vos souvenirs de ce jour\nnovembre 16\nAu fil des années\nIl y a 2 ans\nAfficher les photos\n"
    "Revivez vos meilleurs moments de ce jour.\nVous recevez cet e-mail car vous avez activé les souvenirs "
    "dans OneDrive. Pour ne plus recevoir ces e-mails, mettez à jour vos paramètres de notification.\n"
    "Microsoft Corporation, One Microsoft Way, Redmond, WA 98052"
)


def test_notification_onedrive_d_un_expediteur_connu_non_signalee():
    r = analyzer.analyze(SOUVENIRS_ONEDRIVE, channel="email-extension", sender="photos@onedrive.com")
    assert r["label"] == "LEGITIME"


def test_expediteur_connu_ne_sauve_pas_une_usurpation():
    r = analyzer.analyze(
        "Votre compte Microsoft sera suspendu. Confirmez votre mot de passe sur http://micros0ft-verif.xyz/login",
        channel="email-extension", sender="security@microsoft.com",
    )
    assert r["label"] == "PHISHING"


def test_messagerie_grand_public_et_faux_sous_domaine_non_reconnus():
    from analyzer import is_trusted_sender
    assert is_trusted_sender("OneDrive <photos@onedrive.com>")
    assert not is_trusted_sender("quelquun@gmail.com")
    assert not is_trusted_sender("photos@onedrive.com.evil.tk")
    assert not is_trusted_sender("inconnu")


ALERTE_ECOBANK = (
    "Transactional Alert\nNotification de transaction\nCher(e) client(e),\n"
    "Nous vous informons qu'une transaction a été effectuée sur votre compte.\n"
    "Montant : 25 000 XOF\nSolde disponible : 143 250 XOF\n"
    "Si vous n'êtes pas à l'origine de cette opération, veuillez contacter immédiatement notre service client "
    "au +228 22 21 03 03.\nEcobank ne vous demandera jamais votre code PIN ni votre mot de passe.\n"
    "Téléchargez l'application Ecobank Mobile : https://ecobank.com/app"
)


def test_vraie_alerte_ecobank_verifiee_non_signalee():
    r = analyzer.analyze(ALERTE_ECOBANK, channel="email-extension", sender="noreply@ecobank.com",
                         sender_auth={"dmarc": "pass", "domain": "ecobank.com"})
    assert r["label"] == "LEGITIME"


def test_alerte_ecobank_sans_verification_jamais_plus_que_prudence():
    r = analyzer.analyze(ALERTE_ECOBANK, channel="email-extension", sender="noreply@ecobank.com")
    assert r["label"] in ("LEGITIME", "SUSPECT")


def test_faux_mail_ecobank_d_un_autre_domaine_reste_dangereux():
    r = analyzer.analyze(ALERTE_ECOBANK, channel="email-extension", sender="alerte@ecobank-securite.com",
                         sender_auth={"dmarc": "pass", "domain": "ecobank-securite.com"})
    assert r["label"] == "PHISHING"


def test_adresse_ecobank_usurpee_dmarc_en_echec_reste_dangereuse():
    r = analyzer.analyze(ALERTE_ECOBANK, channel="email-extension", sender="noreply@ecobank.com",
                         sender_auth={"dmarc": "fail", "domain": "ecobank.com"})
    assert r["label"] == "PHISHING"
    assert "DMARC" in r["reasons"][0]


def test_vraie_banque_qui_demande_le_code_pin_reste_signalee():
    r = analyzer.analyze("Cher client, confirmez votre code PIN en répondant à ce message sous 24h.",
                         channel="email-extension", sender="noreply@ecobank.com",
                         sender_auth={"dmarc": "pass", "domain": "ecobank.com"})
    assert r["label"] != "LEGITIME"


def test_dmarc_d_un_autre_domaine_ne_verifie_pas_l_expediteur():
    from analyzer import sender_trust
    assert sender_trust("noreply@ecobank.com", {"dmarc": "pass", "domain": "ecobank.com"}) == "verified"
    assert sender_trust("noreply@ecobank.com", {"dmarc": "pass", "domain": "autre.com"}) == "official"
    assert sender_trust("noreply@ecobank.com", None) == "official"

import uuid


def _vu(app_module, domain, sender):
    conn = app_module.get_db()
    conn.execute(
        "INSERT INTO domain_sightings (domain, sender, analysis_id, timestamp) VALUES (?, ?, NULL, ?)",
        (domain, sender, "2026-09-23 11:43:46"),
    )
    conn.commit()
    conn.close()


def test_labos_de_formation_ne_sont_pas_des_campagnes(app_module):
    """Les liens des labos Fortinet / Hackviser deja enregistres ne doivent plus
    apparaitre dans Campagnes detectees."""
    labo = f"192-168-2-2--14002--92305-{uuid.uuid4().hex[:6]}.fra.labs.training.fortinet.com"
    vrai = f"arnaque-{uuid.uuid4().hex[:8]}.xyz"
    for sender in ("a@example.com", "b@example.com"):
        _vu(app_module, labo, sender)
        _vu(app_module, "app.hackviser.com", sender)
        _vu(app_module, vrai, sender)

    domaines = {d for c in app_module.get_active_campaigns() for d in c["domains"]}
    assert vrai in domaines
    assert labo not in domaines
    assert "app.hackviser.com" not in domaines


def test_dashboard_titre_en_francais(client, user):
    email, password, _ = user
    client.post("/login", data={"email": email, "password": password})
    html = client.get("/").get_data(as_text=True)
    assert "campaignRow" in html
    assert "Campagnes détectées" in html
    assert "Threat Intelligence" not in html

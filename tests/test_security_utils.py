from security import RateLimiter, safe_next_url


def test_safe_next_url_accepte_chemin_interne():
    assert safe_next_url("/settings", "/") == "/settings"


def test_safe_next_url_refuse_les_redirections_externes():
    for bad in ["https://pirate.example", "//pirate.example", "/\\pirate.example",
                "\\\\pirate.example", "javascript:alert(1)", "pirate.example"]:
        assert safe_next_url(bad, "/") == "/", bad


def test_safe_next_url_vide():
    assert safe_next_url(None, "/") == "/"
    assert safe_next_url("", "/") == "/"


def test_rate_limiter_bloque_au_dela_de_la_limite():
    rl = RateLimiter(limit=3, window=60)
    assert all(rl.hit("ip") for _ in range(3))
    assert rl.hit("ip") is False
    assert rl.hit("autre-ip") is True
    rl.reset("ip")
    assert rl.hit("ip") is True

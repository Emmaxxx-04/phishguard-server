"""
Protections transverses de l'application web FishGuard :
- limitation de debit (anti force brute / anti abus de quota),
- validation des redirections apres connexion (anti open-redirect),
- verification d'origine des requetes modifiantes (anti CSRF),
- configuration CORS restreinte.

Le limiteur est en memoire : suffisant tant que l'application tourne avec un
seul worker gunicorn (cf. Procfile). Avec plusieurs workers/instances, il
faudra le deplacer dans Redis ou Postgres.
"""
import os
import threading
import time
from collections import defaultdict, deque
from urllib.parse import urlparse


class RateLimiter:
    """Fenetre glissante : au plus `limit` evenements par `window` secondes
    pour une meme cle (ex: IP, IP+email)."""

    def __init__(self, limit, window):
        self.limit = limit
        self.window = window
        self._hits = defaultdict(deque)
        self._lock = threading.Lock()

    def hit(self, key):
        """Enregistre une tentative. Retourne True si elle est autorisee,
        False si la limite est depassee."""
        now = time.monotonic()
        with self._lock:
            q = self._hits[key]
            while q and now - q[0] > self.window:
                q.popleft()
            if len(q) >= self.limit:
                return False
            q.append(now)
            # Nettoyage opportuniste pour eviter que le dict grossisse sans fin
            if len(self._hits) > 10000:
                for k in [k for k, v in self._hits.items() if not v]:
                    del self._hits[k]
            return True

    def reset(self, key=None):
        with self._lock:
            if key is None:
                self._hits.clear()
            else:
                self._hits.pop(key, None)


def safe_next_url(target, fallback):
    """N'accepte qu'un chemin relatif interne ("/settings"), jamais une URL
    absolue ("https://site-pirate.com") ni protocole-relative ("//site-pirate.com"),
    sinon la page de connexion servirait de tremplin pour du phishing."""
    if not target:
        return fallback
    target = target.strip().replace("\\", "/")
    parsed = urlparse(target)
    if parsed.scheme or parsed.netloc:
        return fallback
    if not target.startswith("/") or target.startswith("//"):
        return fallback
    return target


def client_ip(request):
    """IP du client. Render place l'IP reelle en premier dans X-Forwarded-For."""
    forwarded = request.headers.get("X-Forwarded-For", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.remote_addr or "inconnue"


def is_same_origin(request):
    """Pour une requete modifiante authentifiee par cookie de session :
    l'en-tete Origin (ou a defaut Referer) doit correspondre au site lui-meme.
    Les navigateurs envoient toujours Origin sur un POST cross-site, donc un
    site tiers ne peut pas faire agir un utilisateur connecte a son insu."""
    expected = request.host_url.rstrip("/")
    allowed = {expected}
    base = os.getenv("APP_BASE_URL", "").rstrip("/")
    if base:
        allowed.add(base)
    # Derriere le proxy HTTPS de Render, request.host_url peut etre en http://
    if expected.startswith("http://"):
        allowed.add("https://" + expected[len("http://"):])

    origin = request.headers.get("Origin")
    if origin:
        return origin.rstrip("/") in allowed
    referer = request.headers.get("Referer")
    if referer:
        p = urlparse(referer)
        return f"{p.scheme}://{p.netloc}" in allowed
    # Ni Origin ni Referer : client non-navigateur (curl, script). Un
    # navigateur victime d'une attaque CSRF envoie toujours l'un des deux.
    return True

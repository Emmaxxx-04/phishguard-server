"""
Protections transverses de l'application web FishGuard :
- limitation de debit (anti force brute / anti abus de quota),
- validation des redirections apres connexion (anti open-redirect),
- verification d'origine des requetes modifiantes (anti CSRF),
- configuration CORS restreinte,
- en-tetes de securite (CSP...) et masquage des donnees personnelles dans
  les journaux.

Le limiteur est en memoire : suffisant tant que l'application tourne avec un
seul worker gunicorn (cf. Procfile). Avec plusieurs workers/instances, il
faudra le deplacer dans Redis ou Postgres.
"""
import hashlib
import unicodedata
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
    """IP du client, utilisee comme cle de limitation de debit.

    Le premier element de X-Forwarded-For est fourni par le client lui-meme :
    un attaquant peut y mettre n'importe quoi pour changer d'"IP" a chaque
    tentative. Si TRUSTED_PROXY_HOPS vaut N (nombre de proxys de confiance
    devant l'application), on prend le N-ieme element en partant de la droite,
    c'est-a-dire l'adresse ajoutee par notre propre proxy, impossible a forger.
    Sans cette variable, on garde l'ancien comportement (premier element)."""
    forwarded = [p.strip() for p in request.headers.get("X-Forwarded-For", "").split(",") if p.strip()]
    if forwarded:
        hops = os.getenv("TRUSTED_PROXY_HOPS", "").strip()
        if hops.isdigit() and int(hops) > 0:
            return forwarded[max(len(forwarded) - int(hops), 0)]
        return forwarded[0]
    return request.remote_addr or "inconnue"


def mask_email(addr):
    """Masque une adresse email pour les journaux : "kofi.mensah@gmail.com"
    devient "k***@gmail.com". Les journaux de l'hebergeur ne doivent pas
    contenir de donnees personnelles en clair (loi togolaise 2019-014)."""
    if not addr or "@" not in str(addr):
        return "***"
    local, _, domain = str(addr).partition("@")
    return f"{local[:1]}***@{domain}"


def hash_token(token):
    """Empreinte SHA-256 d'un jeton (lien de verification ou de
    reinitialisation). On ne stocke que l'empreinte : une fuite de la base ne
    donne pas de liens utilisables pour prendre le controle des comptes."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def clean_header(value, max_len=200):
    """Retire les retours a la ligne d'une valeur destinee a un en-tete
    d'email (Subject, Reply-To) : empeche l'injection d'en-tetes."""
    return " ".join(str(value or "").split())[:max_len]


DISPLAY_NAME_MAX = 40


def clean_display_name(value):
    """Nettoie un nom affiche choisi librement (accents, espaces, emojis).
    Retire les caracteres invisibles ou de controle, dont ceux qui
    retournent le sens du texte (U+202E) et servent a se faire passer pour
    quelqu'un d'autre ; garde ceux qui composent les emojis (ZWJ, drapeaux).
    L'echappement HTML reste fait par les gabarits."""
    text = unicodedata.normalize("NFC", str(value or ""))
    kept = []
    for ch in text:
        cat = unicodedata.category(ch)
        if ch == "\u200d" or 0xE0020 <= ord(ch) <= 0xE007F:
            kept.append(ch)
        elif cat in ("Cc", "Cf", "Cs", "Co", "Cn", "Zl", "Zp"):
            kept.append(" " if ch in "\t\n\r" else "")
        else:
            kept.append(ch)
    return " ".join("".join(kept).split())


# Politique de securite du contenu (CSP) : le navigateur refuse de charger
# des scripts, styles ou polices venant d'ailleurs que les sources listees.
# 'unsafe-inline' reste necessaire tant que les pages contiennent des scripts
# et styles en ligne ; frame-ancestors, form-action, base-uri et object-src
# apportent deja une vraie protection (clickjacking, vol de formulaire...).
CONTENT_SECURITY_POLICY = "; ".join([
    "default-src 'self'",
    "script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net",
    "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com",
    "font-src 'self' https://fonts.gstatic.com data:",
    "img-src 'self' data: blob:",
    "media-src 'self' blob:",
    "connect-src 'self'",
    "object-src 'none'",
    "base-uri 'self'",
    # Le formulaire "Payer" redirige vers la page de paiement hebergee
    # FedaPay : Chrome/Edge appliquent form-action a toute la chaine de
    # redirections, il faut donc autoriser ces domaines.
    "form-action 'self' https://*.fedapay.com",
    "frame-ancestors 'none'",
])

PERMISSIONS_POLICY = "camera=(self), microphone=(), geolocation=(), payment=(), usb=(), interest-cohort=()"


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

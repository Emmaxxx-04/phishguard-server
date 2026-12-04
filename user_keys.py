"""
Cles API personnelles (extension navigateur, application mobile, scripts).

Seule l'empreinte SHA-256 de chaque cle est stockee, avec ses 8 premiers
caracteres pour que l'utilisateur la reconnaisse dans la liste. La cle
complete n'est montree qu'une fois, au moment de sa creation : une fuite de
la base ne donne aucune cle utilisable, et le serveur ne peut plus la
"relire" pour personne.

Chaque appareil recoit sa propre cle, revocable seule, sans casser les autres.

Le format reste 48 caracteres hexadecimaux (comme avant) pour que les
extensions deja installees (v1.1.0 et anterieures) acceptent toujours une
nouvelle cle collee a la main.
"""
import secrets
from datetime import datetime, timedelta

from security import hash_token

KEY_DISPLAY_PREFIX_LEN = 8
MAX_ACTIVE_KEYS = 20
# last_used_at n'est rafraichi qu'au plus une fois par heure et par cle, pour
# ne pas ecrire en base a chaque analyse.
LAST_USED_REFRESH = timedelta(hours=1)


def _now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def generate_raw_key():
    return secrets.token_hex(24)


def init_user_key_tables(conn):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS user_api_keys (
            id SERIAL PRIMARY KEY,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            name TEXT NOT NULL,
            key_prefix TEXT NOT NULL,
            key_hash TEXT UNIQUE NOT NULL,
            created_at TEXT NOT NULL,
            last_used_at TEXT,
            revoked_at TEXT
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_user_api_keys_user ON user_api_keys(user_id)")
    migrate_plaintext_keys(conn)


def migrate_plaintext_keys(conn):
    """Migration des cles stockees en clair (colonne users.api_key) : chaque
    cle existante est hachee dans user_api_keys puis effacee de users. Elle
    continue de fonctionner a l'identique : les extensions et applis deja
    configurees ne voient aucune difference. Idempotent."""
    rows = conn.execute("SELECT id, api_key, created_at FROM users WHERE api_key IS NOT NULL").fetchall()
    for row in rows:
        raw = row["api_key"]
        conn.execute(
            "INSERT INTO user_api_keys (user_id, name, key_prefix, key_hash, created_at) "
            "VALUES (?, ?, ?, ?, ?) ON CONFLICT (key_hash) DO NOTHING",
            (row["id"], "Clé principale (avant décembre 2026)", raw[:KEY_DISPLAY_PREFIX_LEN],
             hash_token(raw), row["created_at"] or _now()))
        conn.execute("UPDATE users SET api_key = NULL WHERE id = ?", (row["id"],))
    return len(rows)


def count_active_keys(conn, user_id):
    return conn.execute(
        "SELECT COUNT(*) c FROM user_api_keys WHERE user_id = ? AND revoked_at IS NULL", (user_id,)
    ).fetchone()["c"]


def create_user_key(conn, user_id, name):
    """Cree une cle et renvoie (cle_en_clair, id). La cle en clair n'est
    jamais stockee : l'appelant doit la montrer tout de suite. Renvoie
    (None, None) si le plafond de cles actives est atteint."""
    if count_active_keys(conn, user_id) >= MAX_ACTIVE_KEYS:
        return None, None
    raw = generate_raw_key()
    cur = conn.execute(
        "INSERT INTO user_api_keys (user_id, name, key_prefix, key_hash, created_at) "
        "VALUES (?, ?, ?, ?, ?) RETURNING id",
        (user_id, (name or "Clé sans nom").strip()[:60] or "Clé sans nom",
         raw[:KEY_DISPLAY_PREFIX_LEN], hash_token(raw), _now()))
    return raw, cur.lastrowid


def resolve_user_key(conn, raw_key):
    """Renvoie la ligne de la cle active correspondante, ou None."""
    if not raw_key:
        return None
    row = conn.execute(
        "SELECT k.id, k.user_id, k.last_used_at FROM user_api_keys k "
        "WHERE k.key_hash = ? AND k.revoked_at IS NULL", (hash_token(raw_key),)
    ).fetchone()
    if not row:
        return None
    threshold = (datetime.now() - LAST_USED_REFRESH).strftime("%Y-%m-%d %H:%M:%S")
    if not row["last_used_at"] or row["last_used_at"] < threshold:
        conn.execute("UPDATE user_api_keys SET last_used_at = ? WHERE id = ?", (_now(), row["id"]))
        conn.commit()
    return row


def revoke_user_key(conn, user_id, key_id):
    """Revoque une cle de l'utilisateur. Renvoie True si une cle active a
    ete revoquee."""
    cur = conn.execute(
        "UPDATE user_api_keys SET revoked_at = ? WHERE id = ? AND user_id = ? AND revoked_at IS NULL",
        (_now(), key_id, user_id))
    return cur.rowcount > 0


def revoke_raw_key(conn, user_id, raw_key):
    """Revoque la cle donnee en clair si elle appartient a l'utilisateur
    (rotation : l'extension remplace son ancienne cle par une nouvelle)."""
    if not raw_key:
        return False
    cur = conn.execute(
        "UPDATE user_api_keys SET revoked_at = ? WHERE key_hash = ? AND user_id = ? AND revoked_at IS NULL",
        (_now(), hash_token(raw_key), user_id))
    return cur.rowcount > 0


def list_user_keys(conn, user_id):
    return conn.execute(
        "SELECT id, name, key_prefix, created_at, last_used_at, revoked_at FROM user_api_keys "
        "WHERE user_id = ? ORDER BY revoked_at IS NOT NULL, id DESC", (user_id,)
    ).fetchall()

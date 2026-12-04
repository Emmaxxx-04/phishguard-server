"""
Paiement en ligne des paliers entreprise (Silure, Caviar).

Prestataire : FedaPay (Mobile Money Moov/Flooz et T-Money au Togo, cartes
Visa/Mastercard), via sa page de paiement hebergee : FishGuard ne voit
jamais un numero de carte ni un code Mobile Money.

Deroulement :
1. l'administrateur de l'organisation choisit un palier et une duree ;
2. on cree une ligne `payments` (statut pending) puis une transaction
   FedaPay, et on redirige vers la page de paiement FedaPay ;
3. au retour (callback_url) et a chaque webhook, on RELIT la transaction
   chez FedaPay avec la cle secrete : on ne croit jamais les parametres de
   l'URL ni le corps du webhook. Si elle est approuvee et que le montant
   correspond, le palier est active pour la duree payee.

Configuration (variables d'environnement) :
- FEDAPAY_SECRET_KEY : cle secrete (sk_sandbox_... ou sk_live_...) ;
- FEDAPAY_ENV : "sandbox" (defaut) ou "live".
Sans cle : en local et dans les tests, un mode SIMULATION remplace FedaPay
(page "Payer (test)") ; en production, le paiement en ligne est masque et
on retombe sur la demande traitee par l'equipe FishGuard. PAYMENT_SIMULATION=1
force la simulation (pour une demonstration), jamais a activer en vrai.
"""
import os
import secrets
from datetime import datetime, timedelta

import requests

PERIODS = (1, 3, 12)          # durees proposees, en mois
DAYS_PER_MONTH = 30
GRACE_DAYS = 3                # delai apres echeance avant retour a Corail
CURRENCY = "XOF"

FEDAPAY_BASES = {
    "sandbox": "https://sandbox-api.fedapay.com",
    "live": "https://api.fedapay.com",
}


def _fmt(dt):
    return dt.strftime("%Y-%m-%d %H:%M:%S")


def _parse(value):
    try:
        return datetime.strptime(value, "%Y-%m-%d %H:%M:%S")
    except (TypeError, ValueError):
        return None


# ---------------------------------------------------------------------------
# Schema
# ---------------------------------------------------------------------------
def init_payment_tables(conn):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS payments (
            id SERIAL PRIMARY KEY,
            reference TEXT UNIQUE NOT NULL,
            org_id INTEGER NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            plan TEXT NOT NULL,
            months INTEGER NOT NULL,
            amount INTEGER NOT NULL,
            currency TEXT NOT NULL DEFAULT 'XOF',
            provider TEXT NOT NULL,
            provider_tx_id TEXT,
            payment_url TEXT,
            status TEXT NOT NULL DEFAULT 'pending',
            created_by INTEGER REFERENCES users(id),
            created_at TEXT,
            paid_at TEXT
        )
    """)
    cols = [r["column_name"] for r in conn.execute(
        "SELECT column_name FROM information_schema.columns WHERE table_name = 'organizations'"
    ).fetchall()]
    if "plan_expires_at" not in cols:
        # NULL = pas d'echeance (Corail, ou palier active a la main par l'admin)
        conn.execute("ALTER TABLE organizations ADD COLUMN plan_expires_at TEXT")


# ---------------------------------------------------------------------------
# Prestataires
# ---------------------------------------------------------------------------
class PaymentError(Exception):
    """Le prestataire a refuse ou n'a pas repondu."""


class FedaPayProvider:
    name = "fedapay"
    label = "FedaPay"
    is_test = False

    def __init__(self, secret_key, env="sandbox", timeout=15):
        self.secret_key = secret_key
        self.env = env if env in FEDAPAY_BASES else "sandbox"
        self.base = FEDAPAY_BASES[self.env]
        self.timeout = timeout
        self.is_test = self.env == "sandbox"

    def _call(self, method, path, json=None):
        try:
            res = requests.request(
                method, f"{self.base}/v1{path}", json=json, timeout=self.timeout,
                headers={"Authorization": f"Bearer {self.secret_key}", "Content-Type": "application/json"},
            )
        except requests.RequestException as e:
            raise PaymentError(f"FedaPay injoignable : {type(e).__name__}") from e
        if res.status_code >= 400:
            raise PaymentError(f"FedaPay a repondu {res.status_code}")
        try:
            return res.json()
        except ValueError as e:
            raise PaymentError("Reponse FedaPay illisible") from e

    @staticmethod
    def _transaction(payload):
        # Les reponses FedaPay emballent l'objet sous la cle "v1/transaction"
        if isinstance(payload, dict):
            for key in ("v1/transaction", "transaction"):
                if isinstance(payload.get(key), dict):
                    return payload[key]
        return payload if isinstance(payload, dict) else {}

    def create_checkout(self, *, amount, description, callback_url, customer):
        body = {
            "description": description,
            "amount": int(amount),
            "currency": {"iso": CURRENCY},
            "callback_url": callback_url,
            "customer": customer,
        }
        tx = self._transaction(self._call("POST", "/transactions", body))
        tx_id = tx.get("id")
        if not tx_id:
            raise PaymentError("Transaction FedaPay sans identifiant")
        token = self._call("POST", f"/transactions/{tx_id}/token")
        url = token.get("url") if isinstance(token, dict) else None
        if not url:
            raise PaymentError("FedaPay n'a pas fourni de lien de paiement")
        return str(tx_id), url

    def fetch_status(self, tx_id):
        """Retourne (statut, montant) tels que FedaPay les connait."""
        tx = self._transaction(self._call("GET", f"/transactions/{tx_id}"))
        return tx.get("status"), tx.get("amount")


class SimulatedProvider:
    """Remplace FedaPay en local et dans les tests : la "page de paiement"
    est une page FishGuard avec deux boutons, Payer (test) et Annuler."""
    name = "simulation"
    label = "Simulation"
    is_test = True

    def __init__(self):
        self.results = {}

    def create_checkout(self, *, amount, description, callback_url, customer):
        tx_id = "sim_" + secrets.token_hex(8)
        self.results[tx_id] = ("pending", int(amount))
        return tx_id, None  # l'URL est construite par la route (simulation)

    def settle(self, tx_id, status):
        if tx_id in self.results:
            self.results[tx_id] = (status, self.results[tx_id][1])

    def fetch_status(self, tx_id):
        return self.results.get(tx_id, (None, None))


def build_provider(env=os.environ, is_production=False):
    key = (env.get("FEDAPAY_SECRET_KEY") or "").strip()
    if key:
        return FedaPayProvider(key, (env.get("FEDAPAY_ENV") or "sandbox").strip().lower())
    if not is_production or env.get("PAYMENT_SIMULATION") == "1":
        return SimulatedProvider()
    return None


# ---------------------------------------------------------------------------
# Echeances
# ---------------------------------------------------------------------------
def enforce_expiry(conn, org):
    """Si le palier paye a expire (delai de grace compris), l'organisation
    repasse sur Corail. Retourne la ligne a jour."""
    if not org or not org.get("plan_expires_at") or org["plan"] == "corail":
        return org
    expires = _parse(org["plan_expires_at"])
    if expires and datetime.now() > expires + timedelta(days=GRACE_DAYS):
        conn.execute("UPDATE organizations SET plan = 'corail', plan_expires_at = NULL WHERE id = ?", (org["id"],))
        conn.commit()
        return conn.execute("SELECT * FROM organizations WHERE id = ?", (org["id"],)).fetchone()
    return org


def new_expiry(org, plan_code, months, now=None):
    """Meme palier encore actif : on prolonge a partir de l'echeance.
    Sinon (premier paiement, changement de palier) : a partir d'aujourd'hui."""
    now = now or datetime.now()
    start = now
    current = _parse(org.get("plan_expires_at")) if org else None
    if org and org["plan"] == plan_code and current and current > now:
        start = current
    return start + timedelta(days=DAYS_PER_MONTH * months)


def apply_if_paid(conn, provider, payment):
    """Relit la transaction chez le prestataire et active le palier si elle
    est approuvee et du bon montant. Idempotent. Retourne le statut final."""
    if payment["status"] == "approved":
        return "approved"
    if not provider or provider.name != payment["provider"] or not payment["provider_tx_id"]:
        return payment["status"]
    status, amount = provider.fetch_status(payment["provider_tx_id"])
    if status in ("approved", "transferred"):
        try:
            paid_amount = int(amount)
        except (TypeError, ValueError):
            paid_amount = None
        if paid_amount != payment["amount"]:
            conn.execute("UPDATE payments SET status = 'amount_mismatch' WHERE id = ? AND status = 'pending'",
                         (payment["id"],))
            conn.commit()
            return "amount_mismatch"
        claimed = conn.execute(
            "UPDATE payments SET status = 'approved', paid_at = ? WHERE id = ? AND status <> 'approved' RETURNING id",
            (_fmt(datetime.now()), payment["id"])).fetchone()
        if claimed:
            org = conn.execute("SELECT * FROM organizations WHERE id = ?", (payment["org_id"],)).fetchone()
            expires = new_expiry(org, payment["plan"], payment["months"])
            conn.execute("UPDATE organizations SET plan = ?, plan_expires_at = ? WHERE id = ?",
                         (payment["plan"], _fmt(expires), payment["org_id"]))
            conn.execute("UPDATE plan_requests SET status = 'done', handled_at = ? WHERE org_id = ? AND status = 'pending'",
                         (_fmt(datetime.now()), payment["org_id"]))
        conn.commit()
        return "approved"
    if status in ("declined", "canceled", "refunded"):
        conn.execute("UPDATE payments SET status = ? WHERE id = ? AND status = 'pending'", (status, payment["id"]))
        conn.commit()
        return status
    return payment["status"]

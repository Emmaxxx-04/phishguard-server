"""
Paliers de l'offre entreprise FishGuard.

Les quotas et les prix sont regroupes ICI pour pouvoir les ajuster sans
toucher au reste du code. Un prix a None s'affiche "Sur devis".
Prix provisoires (approximatifs) en attendant le modele financier
(onglet Revenus) : a ajuster ici.
"""

PLANS = {
    "corail": {
        "name": "Corail",
        "tagline": "Pour démarrer : petite équipe, association, école",
        "price_fcfa_month": 0,
        "monthly_api_quota": 1_000,
        "max_members": 5,
        "max_api_keys": 1,
        "features": [
            "Protection des membres (extension, mobile)",
            "Tableau de bord des menaces de l'équipe",
            "1 clé API, 1 000 analyses par mois",
        ],
    },
    "silure": {
        "name": "Silure",
        "tagline": "PME, cabinets, agences",
        "price_fcfa_month": 25_000,
        "monthly_api_quota": 20_000,
        "max_members": 50,
        "max_api_keys": 5,
        "features": [
            "Jusqu'à 50 membres",
            "5 clés API, 20 000 analyses par mois",
            "Rapport mensuel des menaces",
            "Support par email et WhatsApp",
        ],
    },
    "caviar": {
        "name": "Caviar",
        "tagline": "Banques, IMF, opérateurs, grandes entreprises",
        "price_fcfa_month": 150_000,
        "monthly_api_quota": 200_000,
        "max_members": 500,
        "max_api_keys": 20,
        "features": [
            "Jusqu'à 500 membres",
            "20 clés API, 200 000 analyses par mois",
            "Alertes de campagnes ciblant votre marque",
            "Support prioritaire",
        ],
    },
    "enterprise": {
        "name": "Enterprise",
        "tagline": "Volumes et besoins sur mesure",
        "price_fcfa_month": None,
        "monthly_api_quota": None,  # illimite
        "max_members": None,
        "max_api_keys": None,
        "features": [
            "Membres et analyses illimités",
            "Déploiement dédié ou sur vos serveurs",
            "Engagement de service (SLA)",
            "Intégration à vos outils (SIEM, messagerie)",
        ],
    },
}

DEFAULT_PLAN = "corail"
PLAN_ORDER = ["corail", "silure", "caviar", "enterprise"]


def get_plan(code):
    return PLANS.get(code) or PLANS[DEFAULT_PLAN]


def format_price(plan):
    price = plan["price_fcfa_month"]
    if price is None:
        return "Sur devis"
    if price == 0:
        return "Gratuit"
    return f"{price:,} FCFA / mois".replace(",", " ")


def format_limit(value):
    return "Illimité" if value is None else f"{value:,}".replace(",", " ")

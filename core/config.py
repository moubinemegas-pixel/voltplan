"""Configuration centrale de l'application VoltPlan."""

from __future__ import annotations

APP_NAME = "VoltPlan"
APP_TAGLINE = "Dimensionnement électrique & chiffrage"
APP_VERSION = "1.0.0"
DEVISE = "XOF"
SCHEMA_VERSION = 1

# Identifiants de demonstration, utilises uniquement si aucun utilisateur
# n'est configure (variables d'environnement ou .streamlit/secrets.toml).
DEMO_USER = "demo"
DEMO_PASSWORD = "voltplan2026"

NAV_DASHBOARD = "Tableau de bord"
NAV_CABLES = "Carnet de câbles"
NAV_BILAN = "Bilan de puissance"
NAV_DEVIS = "Nomenclature & devis"
NAV_OUTILS = "Outils"
NAV_GUIDE = "Guide & hypothèses"

NAV_OPTIONS = [
    NAV_DASHBOARD,
    NAV_CABLES,
    NAV_BILAN,
    NAV_DEVIS,
    NAV_OUTILS,
    NAV_GUIDE,
]

NAV_ICONS = {
    NAV_DASHBOARD: "◈",
    NAV_CABLES: "⚡",
    NAV_BILAN: "▤",
    NAV_DEVIS: "▦",
    NAV_OUTILS: "⚙",
    NAV_GUIDE: "◎",
}

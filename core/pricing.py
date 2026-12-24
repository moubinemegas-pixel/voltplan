"""Bareme de prix indicatifs (fournitures) utilise pour le pre-chiffrage.

Les montants sont exprimes dans la devise de configuration (XOF par defaut).
Ils constituent une base de travail : chaque prix et chaque quantite restent
modifiables dans l'onglet "Nomenclature & devis".
"""

from __future__ import annotations

# Prix indicatif du metre de cable cuivre par section (mm2), en XOF.
PRIX_CABLE_CUIVRE_M: dict[float, float] = {
    1.5: 252.0, 2.5: 384.0, 4: 570.0, 6: 810.0, 10: 1260.0, 16: 1860.0, 25: 2820.0,
    35: 3840.0, 50: 5280.0, 70: 7080.0, 95: 9300.0, 120: 11520.0, 150: 13920.0,
    185: 16920.0, 240: 21360.0, 300: 25920.0,
}

# Multiplicateur selon la famille de cable.
FACTEUR_TYPE_CABLE: dict[str, float] = {
    "U-1000 R2V (PR)": 1.00,
    "H07V-U / H07V-R (PVC)": 0.72,
    "H07RN-F (souple néoprène)": 1.28,
    "XAV / AR2V (armé)": 1.42,
    "CR1-C1 (sécurité incendie)": 1.65,
    "H1Z2Z2-K (photovoltaïque)": 1.30,
}

FACTEUR_ALUMINIUM = 0.62

# Prix indicatif d'un disjoncteur modulaire selon le calibre (A), en XOF.
PRIX_DISJONCTEUR: dict[float, float] = {
    2: 1440.0, 4: 1440.0, 6: 1560.0, 10: 1680.0, 16: 1920.0, 20: 2280.0, 25: 2760.0,
    32: 3480.0, 40: 5280.0, 50: 7080.0, 63: 9300.0, 80: 12900.0, 100: 17700.0,
    125: 22800.0, 160: 33600.0, 200: 46800.0, 250: 61200.0, 315: 87000.0,
    400: 126000.0, 500: 168000.0, 630: 228000.0, 800: 312000.0, 1000: 390000.0,
}

FACTEUR_POLES: dict[str, float] = {"2P": 1.0, "4P": 1.85}


def prix_cable_metre(materiau: str, type_cable: str, section_mm2: float) -> float:
    """Prix indicatif du metre de cable (arrondi au centieme)."""
    base = PRIX_CABLE_CUIVRE_M.get(float(section_mm2), 0.0)
    facteur = FACTEUR_TYPE_CABLE.get(type_cable, 1.0)
    if materiau == "Aluminium":
        facteur *= FACTEUR_ALUMINIUM
    return round(base * facteur, 2)


def prix_disjoncteur(calibre_a: float, poles: str = "2P") -> float:
    """Prix indicatif d'un disjoncteur modulaire (arrondi au centieme)."""
    base = PRIX_DISJONCTEUR.get(float(calibre_a))
    if base is None:
        # Calibre hors bareme : extrapolation lineaire simple.
        base = max(PRIX_DISJONCTEUR.values()) * float(calibre_a) / 1000.0
    return round(base * FACTEUR_POLES.get(poles, 1.0), 2)

"""Calculateurs complementaires : compensation reactive, IRVE, conversions."""

from __future__ import annotations

import math
from typing import Any

from .cable import TENSIONS, dimensionner_cable
from .load import courant_estime

# Modules standards de condensateurs (kVAR).
MODULES_CONDENSATEURS: list[float] = [
    5, 7.5, 10, 12.5, 15, 20, 25, 30, 40, 50, 60, 75, 100, 125, 150, 200, 250, 300, 400,
]


def compensation_reactive(
    p_kw: float,
    cos_initial: float,
    cos_cible: float,
    tension: str = "400 V — Triphasé",
) -> dict[str, Any]:
    """Dimensionne une batterie de condensateurs pour relever le facteur de puissance.

    Qc = P * (tan(phi_initial) - tan(phi_cible)).
    """
    if p_kw <= 0:
        raise ValueError("La puissance active doit être strictement positive.")
    if not (0.0 < cos_initial <= 1.0) or not (0.0 < cos_cible <= 1.0):
        raise ValueError("Les facteurs de puissance doivent être compris entre 0 et 1.")
    if cos_cible <= cos_initial + 1e-9:
        raise ValueError("Le facteur de puissance visé doit être supérieur au facteur de puissance initial.")

    phi_initial = math.acos(cos_initial)
    phi_cible = math.acos(cos_cible)
    tan_initial = math.tan(phi_initial)
    tan_cible = math.tan(phi_cible)
    qc_kvar = p_kw * (tan_initial - tan_cible)
    module = next((m for m in MODULES_CONDENSATEURS if m >= qc_kvar - 1e-9), None)
    if module is None:
        module = math.ceil(qc_kvar / 50.0) * 50.0

    i_avant = courant_estime(p_kw * 1000.0, tension, cos_initial)
    i_apres = courant_estime(p_kw * 1000.0, tension, cos_cible)
    reduction_pct = (1.0 - i_apres / i_avant) * 100.0 if i_avant > 0 else 0.0

    return {
        "p_kw": p_kw,
        "cos_initial": cos_initial,
        "cos_cible": cos_cible,
        "tan_initial": round(tan_initial, 4),
        "tan_cible": round(tan_cible, 4),
        "qc_kvar": qc_kvar,
        "module_kvar": module,
        "i_avant_a": round(i_avant, 1),
        "i_apres_a": round(i_apres, 1),
        "reduction_pct": round(reduction_pct, 1),
        "s_avant_kva": round(p_kw / cos_initial, 1),
        "s_apres_kva": round(p_kw / cos_cible, 1),
        "tension": tension,
    }


# Bornes de recharge : couples puissance / courant normalises.
IRVE_PRESETS: dict[str, dict[str, Any]] = {
    "3,7 kW — 16 A monophasé": {
        "puissance_w": 3600.0,
        "tension": "230 V — Monophasé",
        "courant_a": 16,
    },
    "7,4 kW — 32 A monophasé": {
        "puissance_w": 7360.0,
        "tension": "230 V — Monophasé",
        "courant_a": 32,
    },
    "11 kW — 16 A triphasé": {
        "puissance_w": 11000.0,
        "tension": "400 V — Triphasé",
        "courant_a": 16,
    },
    "22 kW — 32 A triphasé": {
        "puissance_w": 22000.0,
        "tension": "400 V — Triphasé",
        "courant_a": 32,
    },
}


def etude_irve(
    preset: str,
    longueur_m: float = 15.0,
    pose: str = "C",
    temperature_c: float = 30.0,
    circuits_groupes: int = 1,
    materiau: str = "Cuivre",
) -> dict[str, Any]:
    """Etude de la ligne dediee d'une borne de recharge (NF C 15-100-7-722)."""
    if preset not in IRVE_PRESETS:
        raise ValueError(f"Puissance IRVE inconnue : {preset}")
    p = IRVE_PRESETS[preset]
    entree = {
        "tension": p["tension"],
        "puissance_w": p["puissance_w"],
        "cos_phi": 1.0,
        "longueur_m": float(longueur_m),
        "materiau": materiau,
        "type_cable": "U-1000 R2V (PR)",
        "pose": pose,
        "application": "IRVE (recharge VE)",
        "temperature_c": float(temperature_c),
        "circuits_groupes": int(circuits_groupes),
        "icc_ka": 0.0,
        "duree_coupure_s": 0.2,
    }
    resultat = dimensionner_cable(**entree)
    return {
        "entree": entree,
        "resultat": resultat,
        "courant_nominal_a": p["courant_a"],
        "preset": preset,
    }


# Conversions AWG / kcmil vers mm2 (section geometrique).
AWG_VERS_MM2: dict[str, float] = {
    "14 AWG": 2.08,
    "12 AWG": 3.31,
    "10 AWG": 5.26,
    "8 AWG": 8.37,
    "6 AWG": 13.3,
    "4 AWG": 21.2,
    "3 AWG": 26.7,
    "2 AWG": 33.6,
    "1 AWG": 42.4,
    "1/0 AWG": 53.5,
    "2/0 AWG": 67.4,
    "3/0 AWG": 85.0,
    "4/0 AWG": 107.0,
    "250 kcmil": 127.0,
    "300 kcmil": 152.0,
    "500 kcmil": 253.0,
}

CV_VERS_KW = 0.7355
BTU_H_VERS_W = 0.29307


def puissance_vers_courant(p_kw: float, tension: str, cos_phi: float = 0.85) -> dict[str, float]:
    """Convertit une puissance active (kW) en courant (A) et puissance apparente (kVA)."""
    if p_kw < 0 or not (0.0 < cos_phi <= 1.0):
        raise ValueError("Valeurs invalides.")
    t = TENSIONS[tension]
    courant = courant_estime(p_kw * 1000.0, tension, cos_phi)
    return {
        "courant_a": courant,
        "s_kva": p_kw / cos_phi,
        "q_kvar": p_kw * math.tan(math.acos(cos_phi)),
        "tension_v": t["v"],
    }

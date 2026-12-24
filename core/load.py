"""Bilan de puissance : circuits, foisonnement et architecture multi-tableaux."""

from __future__ import annotations

import math
import uuid
from typing import Any

from .cable import TENSIONS, calibre_suivant

# Coefficients d'utilisation (Ku) proposes par defaut selon l'usage.
KU_DEFAUT: dict[str, float] = {
    "Éclairage": 1.0,
    "Prises de courant": 0.5,
    "Chauffage électrique": 1.0,
    "Climatisation / PAC": 0.75,
    "Force motrice": 0.75,
    "Cuisson": 0.7,
    "IRVE (recharge VE)": 1.0,
    "Divers": 0.8,
}

TYPES_CIRCUITS: list[str] = list(KU_DEFAUT.keys())

TENSION_GENERALE_DEFAUT = "400 V — Triphasé"


def nouveau_circuit(
    nom: str,
    type_circuit: str = "Divers",
    quantite: int = 1,
    puissance_w: float = 1000.0,
    ku: float | None = None,
) -> dict[str, Any]:
    """Cree un circuit normalise pret a etre stocke dans un tableau."""
    type_circuit = type_circuit if type_circuit in KU_DEFAUT else "Divers"
    ku_valeur = KU_DEFAUT[type_circuit] if ku is None else float(ku)
    ku_valeur = min(1.0, max(0.05, ku_valeur))
    return {
        "id": uuid.uuid4().hex[:8],
        "nom": (str(nom).strip() or "Circuit")[:80],
        "type": type_circuit,
        "quantite": max(1, int(quantite)),
        "puissance_w": max(0.0, float(puissance_w)),
        "ku": round(ku_valeur, 3),
    }


def normaliser_circuit(brut: dict[str, Any]) -> dict[str, Any]:
    """Restaure un circuit depuis un dictionnaire (lecture de projet)."""
    type_circuit = brut.get("type", "Divers")
    type_circuit = type_circuit if type_circuit in KU_DEFAUT else "Divers"
    try:
        quantite = max(1, int(brut.get("quantite", 1)))
    except (TypeError, ValueError):
        quantite = 1
    try:
        puissance = max(0.0, float(brut.get("puissance_w", 0.0)))
    except (TypeError, ValueError):
        puissance = 0.0
    try:
        ku = float(brut.get("ku", KU_DEFAUT[type_circuit]))
    except (TypeError, ValueError):
        ku = KU_DEFAUT[type_circuit]
    ku = min(1.0, max(0.05, ku))
    return {
        "id": str(brut.get("id") or uuid.uuid4().hex[:8]),
        "nom": (str(brut.get("nom", "")).strip() or "Circuit")[:80],
        "type": type_circuit,
        "quantite": quantite,
        "puissance_w": puissance,
        "ku": round(ku, 3),
    }


def puissance_installee(circuit: dict[str, Any]) -> float:
    """Puissance installee d'un circuit (quantite x puissance unitaire)."""
    return float(circuit["quantite"]) * float(circuit["puissance_w"])


def puissance_absorbee(circuit: dict[str, Any]) -> float:
    """Puissance absorbee d'un circuit (installee x Ku)."""
    return puissance_installee(circuit) * float(circuit["ku"])


def resume_tableau(circuits: list[dict[str, Any]]) -> dict[str, float]:
    """Indicateurs cles d'un tableau."""
    return {
        "nb_circuits": len(circuits),
        "nb_departs": sum(int(c["quantite"]) for c in circuits),
        "p_installee_w": sum(puissance_installee(c) for c in circuits),
        "p_absorbe_w": sum(puissance_absorbee(c) for c in circuits),
    }


def courant_estime(puissance_w: float, tension: str, cos_phi: float) -> float:
    """Courant d'emploi estime pour une puissance active donnee."""
    if puissance_w <= 0 or cos_phi <= 0:
        return 0.0
    t = TENSIONS[tension]
    if t["mono"]:
        return puissance_w / (t["v"] * cos_phi)
    return puissance_w / (math.sqrt(3.0) * t["v"] * cos_phi)


# Calibre minimal retenu pour le pre-chiffrage, selon l'usage (A).
CALIBRE_MIN_ESTIMATION: dict[str, float] = {
    "Éclairage": 10.0,
    "Prises de courant": 16.0,
    "Divers": 16.0,
    "Chauffage électrique": 10.0,
    "Climatisation / PAC": 10.0,
    "Force motrice": 10.0,
    "Cuisson": 20.0,
    "IRVE (recharge VE)": 16.0,
}


def calibre_estime_circuit(circuit: dict[str, Any]) -> dict[str, Any]:
    """Estimation majorante du calibre de protection d'un circuit du bilan.

    Le courant est estime avec cos(phi) = 1 et la puissance installee ; le regime
    monophase est retenu jusqu'a 4600 W (20 A en 230 V), le triphase au-dela.
    Un calibre plancher par usage evite les protections sous-dimensionnees sur
    les circuits terminaux (10 A en eclairage, 16 A en prises, etc.).
    Cette estimation sert au pre-chiffrage et reste modifiable dans le devis.
    """
    p = puissance_installee(circuit)
    tension = "230 V — Monophasé" if p <= 4600.0 else "400 V — Triphasé"
    ib = courant_estime(p, tension, 1.0)
    calibre = calibre_suivant(ib) or 1000.0
    plancher = CALIBRE_MIN_ESTIMATION.get(circuit.get("type", "Divers"), 6.0)
    calibre = max(calibre, plancher) if p > 0 else plancher
    return {
        "tension": tension,
        "poles": TENSIONS[tension]["poles"],
        "ib_a": round(ib, 2),
        "calibre_a": calibre,
    }


def bilan_global(
    tableaux: dict[str, list[dict[str, Any]]],
    ks: float = 0.8,
    cos_phi: float = 0.85,
    tension: str = TENSION_GENERALE_DEFAUT,
) -> dict[str, Any]:
    """Bilan de puissance foisonne de l'ensemble des tableaux."""
    ks = min(1.0, max(0.1, float(ks)))
    cos_phi = min(1.0, max(0.5, float(cos_phi)))
    lignes: list[dict[str, Any]] = []

    p_inst_totale = 0.0
    p_abs_totale = 0.0
    for nom, circuits in tableaux.items():
        r = resume_tableau(circuits)
        p_inst_totale += r["p_installee_w"]
        p_abs_totale += r["p_absorbe_w"]
        lignes.append(
            {
                "tableau": nom,
                "nb_circuits": r["nb_circuits"],
                "nb_departs": r["nb_departs"],
                "p_installee_w": r["p_installee_w"],
                "p_absorbe_w": r["p_absorbe_w"],
                "courant_estime_a": courant_estime(r["p_absorbe_w"], tension, cos_phi),
            }
        )

    for ligne in lignes:
        ligne["part_pct"] = (
            ligne["p_absorbe_w"] / p_abs_totale * 100.0 if p_abs_totale > 0 else 0.0
        )

    p_appelee = p_abs_totale * ks
    s_kva = p_appelee / cos_phi / 1000.0 if cos_phi > 0 else 0.0
    i_pointe = courant_estime(p_appelee, tension, cos_phi)
    calibre_principal = calibre_suivant(i_pointe) if i_pointe > 0 else None

    return {
        "tableaux": lignes,
        "p_installee_w": p_inst_totale,
        "p_absorbe_w": p_abs_totale,
        "p_appelee_w": p_appelee,
        "s_kva": s_kva,
        "i_pointe_a": i_pointe,
        "calibre_principal_a": calibre_principal,
        "ks": ks,
        "cos_phi": cos_phi,
        "tension": tension,
    }


def repartition_par_type(tableaux: dict[str, list[dict[str, Any]]]) -> list[dict[str, Any]]:
    """Puissance absorbee agregee par type d'usage (pour graphiques et rapports)."""
    cumul: dict[str, float] = {}
    for circuits in tableaux.values():
        for c in circuits:
            cumul[c["type"]] = cumul.get(c["type"], 0.0) + puissance_absorbee(c)
    total = sum(cumul.values())
    lignes = [
        {
            "type": t,
            "p_absorbe_w": p,
            "part_pct": (p / total * 100.0) if total > 0 else 0.0,
        }
        for t, p in cumul.items()
    ]
    return sorted(lignes, key=lambda x: x["p_absorbe_w"], reverse=True)

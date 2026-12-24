"""Projet d'exemple complet, utile pour decouvrir l'application."""

from __future__ import annotations

import uuid
from typing import Any

from .cable import dimensionner_cable
from .load import TENSION_GENERALE_DEFAUT, nouveau_circuit
from .storage import date_du_jour, nouveau_projet


def _cable(tableau: str, repere: str, **entree: Any) -> dict[str, Any]:
    parametres = {
        "materiau": "Cuivre",
        "type_cable": "U-1000 R2V (PR)",
        "temperature_c": 30.0,
        "circuits_groupes": 1,
        "icc_ka": 0.0,
        "duree_coupure_s": 0.2,
    }
    parametres.update(entree)
    resultat = dimensionner_cable(**parametres)
    return {
        "id": uuid.uuid4().hex[:8],
        "entree": {"tableau": tableau, "repere": repere, **parametres},
        "resultat": resultat,
    }


def exemple_projet() -> dict[str, Any]:
    """Retourne un projet de demonstration realiste (logement collectif R+2)."""
    projet = nouveau_projet("Résidence Les Oliviers — R+2")
    projet["infos"].update(
        {
            "client": "SCI Les Oliviers",
            "reference": "VP-2026-014",
            "auteur": "Bureau d'études VoltPlan",
            "date": date_du_jour(),
            "tva": 20.0,
        }
    )
    projet["reglages"] = {
        "ks": 0.8,
        "cos_phi": 0.85,
        "tension_generale": TENSION_GENERALE_DEFAUT,
        "remise_pct": 0.0,
    }

    def _c(nom: str, type_c: str, qte: int, p_unitaire: float) -> dict[str, Any]:
        return nouveau_circuit(nom, type_c, qte, p_unitaire)

    projet["tableaux"] = {
        "TGBT": [
            _c("Alimentation TD RDC", "Divers", 1, 9000.0),
            _c("Alimentation TD Étage", "Divers", 1, 7000.0),
            _c("IRVE parking", "IRVE (recharge VE)", 2, 7360.0),
            _c("Éclairage extérieur", "Éclairage", 12, 60.0),
        ],
        "TD RDC": [
            _c("Éclairage séjour + cuisine", "Éclairage", 8, 45.0),
            _c("Prises séjour", "Prises de courant", 6, 150.0),
            _c("Prises cuisine", "Prises de courant", 5, 200.0),
            _c("Lave-linge / lave-vaisselle", "Prises de courant", 2, 2200.0),
            _c("Chauffe-eau", "Chauffage électrique", 1, 2000.0),
            _c("Climatisation séjour", "Climatisation / PAC", 1, 3500.0),
        ],
        "TD Étage": [
            _c("Éclairage chambres + dégagement", "Éclairage", 10, 40.0),
            _c("Prises chambres", "Prises de courant", 8, 120.0),
            _c("Radiateurs chambres", "Chauffage électrique", 4, 1000.0),
            _c("Climatisation chambres", "Climatisation / PAC", 3, 2000.0),
            _c("Cumulus", "Chauffage électrique", 1, 1800.0),
        ],
    }

    projet["cables"] = [
        _cable(
            "TGBT", "Départ TD RDC", tension="400 V — Triphasé", puissance_w=9000.0, cos_phi=0.85,
            longueur_m=22.0, pose="C", application="Alimentation tableau", circuits_groupes=1,
            icc_ka=6.0, duree_coupure_s=0.2,
        ),
        _cable(
            "TGBT", "Départ TD Étage", tension="400 V — Triphasé", puissance_w=7000.0, cos_phi=0.85,
            longueur_m=34.0, pose="B", application="Alimentation tableau", circuits_groupes=2,
            icc_ka=4.5, duree_coupure_s=0.2,
        ),
        _cable(
            "TGBT", "IRVE parking 1", tension="230 V — Monophasé", puissance_w=7360.0, cos_phi=1.0,
            longueur_m=18.0, pose="D", application="IRVE (recharge VE)", circuits_groupes=1,
        ),
        _cable(
            "TGBT", "Éclairage extérieur", tension="230 V — Monophasé", puissance_w=720.0, cos_phi=1.0,
            longueur_m=45.0, pose="D", application="Éclairage", circuits_groupes=1,
        ),
        _cable(
            "TD RDC", "Éclairage séjour", tension="230 V — Monophasé", puissance_w=360.0, cos_phi=1.0,
            longueur_m=18.0, pose="A", application="Éclairage", circuits_groupes=2,
        ),
        _cable(
            "TD RDC", "Prises cuisine", tension="230 V — Monophasé", puissance_w=3500.0, cos_phi=0.9,
            longueur_m=16.0, pose="B", application="Prises de courant", circuits_groupes=2,
        ),
        _cable(
            "TD RDC", "Climatisation séjour", tension="230 V — Monophasé", puissance_w=3500.0, cos_phi=0.85,
            longueur_m=14.0, pose="C", application="Force motrice", circuits_groupes=1,
        ),
        _cable(
            "TD Étage", "Radiateurs chambres", tension="230 V — Monophasé", puissance_w=4000.0, cos_phi=1.0,
            longueur_m=24.0, pose="B", application="Chauffage / CVC", circuits_groupes=3,
            temperature_c=35.0,
        ),
    ]
    return projet

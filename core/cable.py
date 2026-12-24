"""Moteur de dimensionnement des cables d'apres la methode NF C 15-100.

Pour chaque section normalisee, on verifie :
  1. le courant admissible corrige Iz >= In (calibre de protection) ;
  2. la chute de tension <= seuil de l'application ;
  3. la contrainte thermique adiabatique (si le courant de court-circuit est fourni) ;
  4. la section minimale imposee par l'usage.

La plus petite section qui satisfait toutes les conditions est retenue.

Hypotheses et valeurs de reference (voir aussi la page "Guide & hypotheses") :
  - Iz de base : tableaux de reference NF C 15-100 pour conducteurs cuivre,
    3 conducteurs charges, a 30 C, modes de pose A a E ;
  - facteurs correctifs : temperature ambiante, groupement de circuits,
    nature du conducteur (Cu / Al), majoration monophase (2 conducteurs charges) ;
  - chute de tension : dU = b * L * Ib * (rho * cos(phi) / S + lambda * sin(phi)),
    avec b = 2 en monophase, b = racine(3) en triphase, rho(Cu) = 0,0225,
    rho(Al) = 0,036 ohm.mm2/m et lambda = 0,08 mOhm/m.
"""

from __future__ import annotations

import math
from typing import Any

SECTIONS_MM2: list[float] = [1.5, 2.5, 4, 6, 10, 16, 25, 35, 50, 70, 95, 120, 150, 185, 240, 300]

CALIBRES_A: list[float] = [
    2, 4, 6, 10, 16, 20, 25, 32, 40, 50, 63, 80, 100, 125,
    160, 200, 250, 315, 400, 500, 630, 800, 1000,
]

TENSIONS: dict[str, dict[str, Any]] = {
    "230 V — Monophasé": {"v": 230.0, "b": 2.0, "mono": True, "poles": "2P", "court": "230 V mono"},
    "400 V — Triphasé": {"v": 400.0, "b": math.sqrt(3.0), "mono": False, "poles": "4P", "court": "400 V tri"},
}

MATERIAUX: list[str] = ["Cuivre", "Aluminium"]

# Resistivite lineique (ohm.mm2/m) aux conditions de fonctionnement.
RHO: dict[str, float] = {"Cuivre": 0.0225, "Aluminium": 0.036}

# Reactance lineique d'un conducteur (ohm/m).
LAMBDA = 0.00008

# Chute de tension maximale admissible et section minimale par usage.
APPLICATIONS: dict[str, dict[str, float]] = {
    "Éclairage": {"du_max": 3.0, "s_min": 1.5},
    "Prises de courant": {"du_max": 5.0, "s_min": 2.5},
    "Chauffage / CVC": {"du_max": 5.0, "s_min": 1.5},
    "Force motrice": {"du_max": 5.0, "s_min": 2.5},
    "IRVE (recharge VE)": {"du_max": 5.0, "s_min": 10.0},
    "Alimentation tableau": {"du_max": 2.0, "s_min": 6.0},
    "Autre / divers": {"du_max": 5.0, "s_min": 1.5},
}

# Types de cables : famille d'isolant (PVC 70 C ou PR/XLPE 90 C).
TYPES_CABLES: dict[str, dict[str, str]] = {
    "U-1000 R2V (PR)": {"isolant": "PR"},
    "H07V-U / H07V-R (PVC)": {"isolant": "PVC"},
    "H07RN-F (souple néoprène)": {"isolant": "PR"},
    "XAV / AR2V (armé)": {"isolant": "PR"},
    "CR1-C1 (sécurité incendie)": {"isolant": "PR"},
    "H1Z2Z2-K (photovoltaïque)": {"isolant": "PR"},
}

# Modes de pose de reference : Iz (A) pour conducteurs cuivre, 3 conducteurs charges.
POSES: dict[str, dict[str, Any]] = {
    "A": {
        "label": "A — Encastré en paroi isolante (conduit)",
        "iz": {
            1.5: 14.5, 2.5: 19.5, 4: 26, 6: 34, 10: 46, 16: 61, 25: 80, 35: 99,
            50: 119, 70: 151, 95: 182, 120: 210, 150: 240, 185: 273, 240: 321, 300: 367,
        },
    },
    "B": {
        "label": "B — Sous conduit, apparent ou encastré",
        "iz": {
            1.5: 17.5, 2.5: 24, 4: 32, 6: 41, 10: 57, 16: 76, 25: 101, 35: 125,
            50: 151, 70: 192, 95: 232, 120: 269, 150: 309, 185: 353, 240: 415, 300: 477,
        },
    },
    "C": {
        "label": "C — Câble fixé au mur / apparent",
        "iz": {
            1.5: 19.5, 2.5: 27, 4: 36, 6: 46, 10: 63, 16: 85, 25: 112, 35: 138,
            50: 168, 70: 213, 95: 258, 120: 299, 150: 344, 185: 392, 240: 461, 300: 530,
        },
    },
    "D": {
        "label": "D — Enterré sous fourreau",
        "iz": {
            1.5: 22, 2.5: 29, 4: 37, 6: 46, 10: 61, 16: 79, 25: 101, 35: 122,
            50: 144, 70: 178, 95: 211, 120: 240, 150: 271, 185: 304, 240: 351, 300: 396,
        },
    },
    "E": {
        "label": "E — Chemin de câbles / air libre",
        "iz": {
            1.5: 23, 2.5: 31, 4: 42, 6: 54, 10: 75, 16: 100, 25: 135, 35: 169,
            50: 207, 70: 268, 95: 328, 120: 382, 150: 441, 185: 506, 240: 599, 300: 693,
        },
    },
}

# Facteurs de correction selon la temperature ambiante (C).
K_TEMP: dict[str, dict[int, float]] = {
    "PVC": {25: 1.03, 30: 1.00, 35: 0.94, 40: 0.87, 45: 0.79, 50: 0.71, 55: 0.61, 60: 0.50},
    "PR": {25: 1.04, 30: 1.00, 35: 0.96, 40: 0.91, 45: 0.87, 50: 0.82, 55: 0.76, 60: 0.71},
}

# Facteurs de groupement (nombre de circuits juxtaposes).
K_GROUPEMENT: dict[int, float] = {
    1: 1.00, 2: 0.80, 3: 0.70, 4: 0.65, 5: 0.60, 6: 0.57, 7: 0.54, 8: 0.52,
    9: 0.50, 12: 0.45, 16: 0.41, 20: 0.38,
}

K_MATERIAU: dict[str, float] = {"Cuivre": 1.0, "Aluminium": 0.78}
K_MONO = 1.15  # majoration pour 2 conducteurs charges

# Coefficient k de l'equation adiabatique S >= Icc * sqrt(t) / k.
K_ADIABATIQUE: dict[str, dict[str, float]] = {
    "Cuivre": {"PVC": 115.0, "PR": 143.0},
    "Aluminium": {"PVC": 76.0, "PR": 94.0},
}

STATUT_CONFORME = "conforme"
STATUT_NON_CONFORME = "non_conforme"


def section_suivante(valeur: float) -> float | None:
    """Plus petite section normalisee superieure ou egale a la valeur demandee."""
    for s in SECTIONS_MM2:
        if s >= valeur - 1e-9:
            return s
    return None


def calibre_suivant(courant_a: float) -> float | None:
    """Plus petit calibre normalise superieur ou egal au courant demande."""
    if courant_a <= 0:
        return None
    for c in CALIBRES_A:
        if c >= courant_a - 1e-9:
            return float(c)
    return None


def facteur_temperature(isolant: str, temperature_c: float) -> float:
    """Facteur de correction thermique (interpolation lineaire)."""
    table = K_TEMP[isolant]
    points = sorted(table.items())
    t = min(max(float(temperature_c), float(points[0][0])), float(points[-1][0]))
    for (t1, k1), (t2, k2) in zip(points, points[1:]):
        if t <= t2:
            return k1 + (k2 - k1) * (t - t1) / (t2 - t1)
    return points[-1][1]


def facteur_groupement(nombre_circuits: int) -> float:
    """Facteur de groupement pour un nombre de circuits donne."""
    n = max(1, int(nombre_circuits))
    valeur = K_GROUPEMENT[1]
    for seuil in sorted(K_GROUPEMENT):
        if n >= seuil:
            valeur = K_GROUPEMENT[seuil]
    return valeur


def dimensionner_cable(
    *,
    tension: str = "400 V — Triphasé",
    puissance_w: float,
    cos_phi: float = 0.85,
    longueur_m: float = 30.0,
    materiau: str = "Cuivre",
    type_cable: str = "U-1000 R2V (PR)",
    pose: str = "C",
    application: str = "Autre / divers",
    temperature_c: float = 30.0,
    circuits_groupes: int = 1,
    icc_ka: float = 0.0,
    duree_coupure_s: float = 0.2,
) -> dict[str, Any]:
    """Dimensionne un depart de cable et retourne le detail complet du calcul."""
    if tension not in TENSIONS:
        raise ValueError(f"Tension inconnue : {tension}")
    if materiau not in RHO:
        raise ValueError(f"Materiau inconnu : {materiau}")
    if pose not in POSES:
        raise ValueError(f"Mode de pose inconnu : {pose}")
    if application not in APPLICATIONS:
        raise ValueError(f"Application inconnue : {application}")
    if type_cable not in TYPES_CABLES:
        raise ValueError(f"Type de cable inconnu : {type_cable}")

    puissance_w = float(puissance_w)
    cos_phi = float(cos_phi)
    longueur_m = float(longueur_m)
    temperature_c = float(temperature_c)
    circuits_groupes = int(circuits_groupes)
    icc_ka = 0.0 if icc_ka is None else float(icc_ka)
    duree_coupure_s = 0.2 if duree_coupure_s is None else float(duree_coupure_s)

    if puissance_w <= 0:
        raise ValueError("La puissance doit être strictement positive.")
    if longueur_m <= 0:
        raise ValueError("La longueur doit être strictement positive.")
    if not (0.0 < cos_phi <= 1.0):
        raise ValueError("Le facteur de puissance doit être compris entre 0 et 1.")
    if not (0.0 <= temperature_c <= 80.0):
        raise ValueError("La température doit être comprise entre 0 et 80 °C.")
    if icc_ka < 0:
        raise ValueError("Le courant de court-circuit ne peut pas être négatif.")
    if duree_coupure_s <= 0:
        raise ValueError("La durée de coupure doit être strictement positive.")

    t = TENSIONS[tension]
    v = t["v"]
    b = t["b"]
    mono = t["mono"]

    # 1. Courant d'emploi et calibre de protection.
    ib = puissance_w / (v * cos_phi) if mono else puissance_w / (math.sqrt(3.0) * v * cos_phi)
    in_a = calibre_suivant(ib)

    # 2. Facteurs de correction du courant admissible.
    isolant = TYPES_CABLES[type_cable]["isolant"]
    k_temp = facteur_temperature(isolant, temperature_c)
    k_grp = facteur_groupement(circuits_groupes)
    k_mat = K_MATERIAU[materiau]
    k_mono = K_MONO if mono else 1.0
    k_total = k_temp * k_grp * k_mat * k_mono

    rho = RHO[materiau]
    sin_phi = math.sqrt(max(0.0, 1.0 - cos_phi ** 2))
    du_max = APPLICATIONS[application]["du_max"]
    s_min_brute = APPLICATIONS[application]["s_min"]
    s_min_req = section_suivante(s_min_brute) or SECTIONS_MM2[-1]

    # 3. Contrainte thermique adiabatique.
    k_ad = K_ADIABATIQUE[materiau][isolant]
    icc_a = icc_ka * 1000.0
    s_cc = (icc_a * math.sqrt(duree_coupure_s) / k_ad) if icc_ka > 0 else 0.0
    s_cc_req = (section_suivante(s_cc) or SECTIONS_MM2[-1]) if s_cc > 0 else 0.0

    def du_pct(section: float) -> float:
        return (b * longueur_m * ib * (rho * cos_phi / section + LAMBDA * sin_phi)) / v * 100.0

    def iz_corrigee(section: float) -> float:
        return POSES[pose]["iz"][section] * k_total

    def admissible_iz(section: float) -> bool:
        return in_a is not None and iz_corrigee(section) >= in_a - 1e-9

    s_du = next((s for s in SECTIONS_MM2 if du_pct(s) <= du_max + 1e-9), None)
    s_iz = next((s for s in SECTIONS_MM2 if admissible_iz(s)), None)

    messages: list[str] = []
    if in_a is None:
        messages.append(
            "Courant d'emploi supérieur au plus grand calibre normalisé (1000 A) : "
            "prévoir plusieurs départs en parallèle."
        )

    retenue: float | None = None
    for s in SECTIONS_MM2:
        if s < s_min_req or s < s_cc_req:
            continue
        if not admissible_iz(s):
            continue
        if du_pct(s) > du_max + 1e-9:
            continue
        retenue = s
        break

    statut = STATUT_CONFORME
    if retenue is None:
        retenue = SECTIONS_MM2[-1]
        statut = STATUT_NON_CONFORME
        if s_du is None:
            messages.append(
                f"Chute de tension supérieure à {du_max:g} % même avec la plus grande section (300 mm²) : "
                "réduire la longueur, augmenter la section par conducteurs en parallèle ou relever la tension."
            )
        if s_iz is None:
            messages.append(
                "Courant admissible insuffisant même avec 300 mm² : augmenter le nombre de conducteurs "
                "en parallèle, améliorer le mode de pose ou répartir la charge."
            )
        if s_cc > SECTIONS_MM2[-1]:
            messages.append(
                "Contrainte thermique de court-circuit supérieure à 300 mm² : prévoir un dispositif "
                "de limitation ou des conducteurs en parallèle."
            )

    # 4. Critere determinant.
    seuils: dict[str, float] = {
        "Section minimale d'usage": float(s_min_req),
        "Vérification adiabatique (court-circuit)": float(s_cc_req),
        "Courant admissible (Iz ≥ In)": float(s_iz or 0.0),
        "Chute de tension": float(s_du or 0.0),
    }
    if statut == STATUT_CONFORME:
        critere = max(seuils, key=lambda cle: seuils[cle])
    else:
        critere = "Aucune section satisfaisante"

    iz_table = POSES[pose]["iz"][retenue]
    iz_corr_retenue = iz_table * k_total
    du_retenue = du_pct(retenue)
    du_volts = du_retenue * v / 100.0

    # Longueur maximale admissible pour la section retenue (critere chute de tension).
    denominateur = b * ib * (rho * cos_phi / retenue + LAMBDA * sin_phi)
    longueur_max = (du_max / 100.0 * v) / denominateur if denominateur > 0 else 0.0

    return {
        "ib_a": round(ib, 2),
        "in_a": in_a,
        "section_mm2": retenue,
        "s_du_mm2": s_du,
        "s_iz_mm2": s_iz,
        "s_cc_mm2": round(s_cc, 2) if icc_ka > 0 else 0.0,
        "s_cc_retenue_mm2": s_cc_req if icc_ka > 0 else 0.0,
        "s_min_mm2": s_min_req,
        "iz_table_a": iz_table,
        "iz_corrigee_a": round(iz_corr_retenue, 2),
        "du_pct": round(du_retenue, 2),
        "du_volts": round(du_volts, 2),
        "du_max_pct": du_max,
        "longueur_max_m": round(longueur_max, 1),
        "k_temp": round(k_temp, 3),
        "k_groupement": round(k_grp, 3),
        "k_materiau": k_mat,
        "k_mono": k_mono,
        "k_total": round(k_total, 4),
        "critere": critere,
        "statut": statut,
        "messages": messages,
    }


def libelle_pose(pose: str) -> str:
    """Libelle lisible d'un mode de pose."""
    return POSES.get(pose, {}).get("label", pose)


def libelle_tension(tension: str) -> str:
    """Forme courte d'une tension (ex. '400 V tri')."""
    return TENSIONS.get(tension, {}).get("court", tension)

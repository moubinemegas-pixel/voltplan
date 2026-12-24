"""Tests du moteur de dimensionnement des câbles (NF C 15-100)."""

from __future__ import annotations

import math

import pytest

from core.cable import (
    APPLICATIONS,
    CALIBRES_A,
    POSES,
    SECTIONS_MM2,
    STATUT_CONFORME,
    STATUT_NON_CONFORME,
    calibre_suivant,
    dimensionner_cable,
    facteur_groupement,
    facteur_temperature,
    libelle_pose,
    section_suivante,
)


class TestNormalisation:
    def test_section_suivante(self):
        assert section_suivante(1.5) == 1.5
        assert section_suivante(2.0) == 2.5
        assert section_suivante(2.6) == 4
        assert section_suivante(300) == 300
        assert section_suivante(301) is None

    def test_calibre_suivant(self):
        assert calibre_suivant(0) is None
        assert calibre_suivant(-3) is None
        assert calibre_suivant(15.7) == 16
        assert calibre_suivant(16) == 16
        assert calibre_suivant(16.1) == 20
        assert calibre_suivant(1000) == 1000
        assert calibre_suivant(1001) is None
        assert CALIBRES_A == sorted(CALIBRES_A)
        assert SECTIONS_MM2 == sorted(SECTIONS_MM2)

    def test_facteur_temperature(self):
        assert facteur_temperature("PVC", 30) == pytest.approx(1.00)
        assert facteur_temperature("PR", 30) == pytest.approx(1.00)
        # interpolation lineaire entre 30 et 35
        assert facteur_temperature("PVC", 32.5) == pytest.approx(0.97)
        assert facteur_temperature("PR", 32.5) == pytest.approx(0.98)
        # bornes
        assert facteur_temperature("PVC", 0) == pytest.approx(1.03)
        assert facteur_temperature("PR", 100) == pytest.approx(0.71)

    def test_facteur_groupement(self):
        assert facteur_groupement(1) == pytest.approx(1.00)
        assert facteur_groupement(2) == pytest.approx(0.80)
        assert facteur_groupement(3) == pytest.approx(0.70)
        assert facteur_groupement(0) == pytest.approx(1.00)
        assert facteur_groupement(10) == pytest.approx(0.50)
        assert facteur_groupement(100) == pytest.approx(0.38)

    def test_libelle_pose(self):
        assert "Encastré" in libelle_pose("A")
        assert libelle_pose("inconnu") == "inconnu"


class TestDimensionnement:
    def test_eclairage_monophase_limite_par_chute_de_tension(self):
        """3600 W en 230 V sur 20 m en pose A : 1,5 mm² tient Iz mais pas la chute de tension."""
        res = dimensionner_cable(
            tension="230 V — Monophasé", puissance_w=3600, cos_phi=1.0, longueur_m=20,
            pose="A", application="Éclairage",
        )
        assert res["ib_a"] == pytest.approx(15.65, abs=0.01)
        assert res["in_a"] == 16
        assert res["k_mono"] == 1.15
        assert res["k_total"] == pytest.approx(1.15)
        assert res["s_iz_mm2"] == 1.5
        assert res["s_du_mm2"] == 2.5
        assert res["section_mm2"] == 2.5
        assert res["critere"] == "Chute de tension"
        assert res["statut"] == STATUT_CONFORME
        assert res["du_pct"] == pytest.approx(2.45, abs=0.01)
        assert res["iz_corrigee_a"] == pytest.approx(22.42, abs=0.01)

    def test_chute_de_tension_triphasee_utilise_racine_de_3(self):
        """La chute de tension triphasée vaut bien √3 × L × Ib × (ρ cos φ / S + λ sin φ)."""
        res = dimensionner_cable(
            tension="400 V — Triphasé", puissance_w=30000, cos_phi=0.85, longueur_m=60,
            pose="C", application="Force motrice",
        )
        ib = 30000 / (math.sqrt(3) * 400 * 0.85)
        section = res["section_mm2"]
        sin_phi = math.sqrt(1 - 0.85 ** 2)
        attendu = math.sqrt(3) * 60 * ib * (0.0225 * 0.85 / section + 0.00008 * sin_phi) / 400 * 100
        assert res["du_pct"] == pytest.approx(attendu, abs=0.01)
        assert res["k_mono"] == 1.0
        # Un calcul oubliant √3 donnerait une chute ~1,73 fois plus faible.
        assert res["du_pct"] > attendu / math.sqrt(3)

    def test_alimentation_tableau_limitee_par_adiabatique(self):
        res = dimensionner_cable(
            tension="400 V — Triphasé", puissance_w=9000, cos_phi=0.85, longueur_m=22,
            pose="C", application="Alimentation tableau", icc_ka=6.0, duree_coupure_s=0.2,
        )
        attendu = 6000 * math.sqrt(0.2) / 143.0  # cuivre / PR
        assert res["s_cc_mm2"] == pytest.approx(attendu, abs=0.01)
        assert res["s_cc_retenue_mm2"] == 25
        assert res["section_mm2"] == 25
        assert "adiabatique" in res["critere"]
        assert res["statut"] == STATUT_CONFORME
        assert res["in_a"] == 16

    def test_sans_court_circuit_pas_de_contrainte_adiabatique(self):
        res = dimensionner_cable(
            tension="400 V — Triphasé", puissance_w=9000, cos_phi=0.85, longueur_m=22,
            pose="C", application="Alimentation tableau",
        )
        assert res["s_cc_mm2"] == 0.0
        assert res["s_cc_retenue_mm2"] == 0.0
        assert res["statut"] == STATUT_CONFORME

    def test_irve_section_minimale_de_10_mm2(self):
        res = dimensionner_cable(
            tension="230 V — Monophasé", puissance_w=7360, cos_phi=1.0, longueur_m=18,
            pose="D", application="IRVE (recharge VE)",
        )
        assert res["section_mm2"] == 10
        assert res["s_min_mm2"] == 10
        assert res["in_a"] == 32
        assert res["du_pct"] == pytest.approx(1.13, abs=0.01)
        assert "Section minimale" in res["critere"]

    def test_cas_impossible_signale_non_conforme(self):
        res = dimensionner_cable(
            tension="230 V — Monophasé", puissance_w=20000, cos_phi=1.0, longueur_m=2000,
            pose="A", application="Éclairage",
        )
        assert res["statut"] == STATUT_NON_CONFORME
        assert res["critere"] == "Aucune section satisfaisante"
        assert res["section_mm2"] == SECTIONS_MM2[-1]
        assert res["du_pct"] > res["du_max_pct"]
        assert any("Chute de tension" in m for m in res["messages"])

    def test_aluminium_demande_une_section_superieure(self):
        kw = dict(
            tension="400 V — Triphasé", puissance_w=30000, cos_phi=0.85, longueur_m=60,
            pose="C", application="Force motrice",
        )
        cuivre = dimensionner_cable(materiau="Cuivre", **kw)
        alu = dimensionner_cable(materiau="Aluminium", **kw)
        assert cuivre["section_mm2"] == 10
        assert alu["section_mm2"] > cuivre["section_mm2"]
        assert alu["k_materiau"] == pytest.approx(0.78)

    def test_facteurs_de_correction_reduisent_iz(self):
        base = dimensionner_cable(
            tension="400 V — Triphasé", puissance_w=20000, cos_phi=0.85, longueur_m=20,
            pose="C", application="Force motrice",
        )
        corrige = dimensionner_cable(
            tension="400 V — Triphasé", puissance_w=20000, cos_phi=0.85, longueur_m=20,
            pose="C", application="Force motrice", temperature_c=45.0, circuits_groupes=4,
        )
        assert corrige["k_temp"] < 1.0
        assert corrige["k_groupement"] == pytest.approx(0.65)
        assert corrige["k_total"] == pytest.approx(base["k_total"] * corrige["k_temp"] * 0.65, rel=1e-3)
        assert corrige["section_mm2"] >= base["section_mm2"]
        # Iz corrigée = Iz tableau × k total
        assert corrige["iz_corrigee_a"] == pytest.approx(
            POSES["C"]["iz"][corrige["section_mm2"]] * corrige["k_total"], abs=0.02
        )

    def test_invariants_pour_chaque_application(self):
        for application in APPLICATIONS:
            res = dimensionner_cable(
                tension="400 V — Triphasé", puissance_w=12000, cos_phi=0.9, longueur_m=35,
                pose="B", application=application,
            )
            assert res["statut"] == STATUT_CONFORME, application
            assert res["section_mm2"] >= res["s_min_mm2"], application
            assert res["iz_corrigee_a"] >= res["in_a"] - 1e-6, application
            assert res["du_pct"] <= res["du_max_pct"] + 1e-6, application
            assert res["section_mm2"] in SECTIONS_MM2

    def test_longueur_max_coherente_avec_le_resultat(self):
        res = dimensionner_cable(
            tension="230 V — Monophasé", puissance_w=2000, cos_phi=0.9, longueur_m=25,
            pose="B", application="Prises de courant",
        )
        assert res["longueur_max_m"] >= 25.0

    def test_courant_hors_bareme(self):
        res = dimensionner_cable(
            tension="400 V — Triphasé", puissance_w=1_500_000, cos_phi=0.85, longueur_m=10, pose="E",
        )
        assert res["in_a"] is None
        assert res["statut"] == STATUT_NON_CONFORME
        assert any("1000 A" in m for m in res["messages"])


class TestValidation:
    @pytest.mark.parametrize(
        "kwargs",
        [
            {"puissance_w": 0},
            {"puissance_w": -100},
            {"longueur_m": 0},
            {"longueur_m": -5},
            {"cos_phi": 0},
            {"cos_phi": 1.2},
            {"temperature_c": 100},
            {"icc_ka": -1},
            {"duree_coupure_s": 0},
        ],
    )
    def test_valeurs_invalides(self, kwargs):
        base = dict(tension="230 V — Monophasé", puissance_w=1000, cos_phi=0.9, longueur_m=10, pose="C")
        base.update(kwargs)
        with pytest.raises(ValueError):
            dimensionner_cable(**base)

    def test_references_inconnues(self):
        base = dict(tension="230 V — Monophasé", puissance_w=1000, longueur_m=10)
        for cle, valeur in [("tension", "12 V"), ("materiau", "Argent"), ("pose", "Z"), ("application", "?"), ("type_cable", "?")]:
            with pytest.raises(ValueError):
                dimensionner_cable(**{**base, cle: valeur})

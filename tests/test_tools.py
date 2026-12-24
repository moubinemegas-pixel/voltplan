"""Tests des calculateurs complémentaires : condensateurs, IRVE, conversions."""

from __future__ import annotations

import math

import pytest

from core.tools import (
    AWG_VERS_MM2,
    BTU_H_VERS_W,
    CV_VERS_KW,
    IRVE_PRESETS,
    compensation_reactive,
    etude_irve,
    puissance_vers_courant,
)


class TestCompensation:
    def test_calcul_de_reference(self):
        res = compensation_reactive(100.0, 0.75, 0.95, "400 V — Triphasé")
        attendu = 100.0 * (math.tan(math.acos(0.75)) - math.tan(math.acos(0.95)))
        assert res["qc_kvar"] == pytest.approx(attendu, rel=1e-6)
        assert res["qc_kvar"] == pytest.approx(55.32, abs=0.01)
        assert res["tan_initial"] == pytest.approx(0.8819, abs=1e-4)
        assert res["tan_cible"] == pytest.approx(0.3287, abs=1e-4)
        # premier module normalisé supérieur
        assert res["module_kvar"] == 60
        assert res["i_avant_a"] == pytest.approx(192.5, abs=0.1)
        assert res["i_apres_a"] == pytest.approx(151.9, abs=0.1)
        assert res["reduction_pct"] == pytest.approx(21.1, abs=0.1)
        assert res["s_avant_kva"] == pytest.approx(133.3, abs=0.1)
        assert res["s_apres_kva"] == pytest.approx(105.3, abs=0.1)

    def test_module_deja_normalise(self):
        res = compensation_reactive(50.0, 0.8, 0.9)
        assert res["qc_kvar"] < res["module_kvar"]
        assert res["module_kvar"] in (5, 7.5, 10, 12.5, 15, 20, 25, 30, 40, 50, 60, 75, 100)

    def test_grosse_installation_hors_bareme(self):
        res = compensation_reactive(5000.0, 0.6, 0.95)
        assert res["module_kvar"] >= res["qc_kvar"]
        assert res["module_kvar"] % 50 == 0

    def test_monophase(self):
        res = compensation_reactive(10.0, 0.8, 1.0, "230 V — Monophasé")
        assert res["i_avant_a"] == pytest.approx(10000 / (230 * 0.8), abs=0.1)
        assert res["i_apres_a"] == pytest.approx(10000 / 230, abs=0.1)

    @pytest.mark.parametrize(
        "args",
        [
            (0, 0.8, 0.95),
            (-10, 0.8, 0.95),
            (100, 0.0, 0.95),
            (100, 0.8, 0.0),
            (100, 0.95, 0.90),  # cible inferieure
            (100, 0.9, 0.9),  # cible egale
        ],
    )
    def test_valeurs_invalides(self, args):
        with pytest.raises(ValueError):
            compensation_reactive(*args)


class TestIRVE:
    def test_borne_7_4_kw(self):
        etude = etude_irve("7,4 kW — 32 A monophasé", longueur_m=18.0, pose="D")
        assert etude["preset"] == "7,4 kW — 32 A monophasé"
        assert etude["courant_nominal_a"] == 32
        e, r = etude["entree"], etude["resultat"]
        assert e["application"] == "IRVE (recharge VE)"
        assert e["cos_phi"] == 1.0
        assert r["section_mm2"] == 10
        assert r["in_a"] == 32
        assert r["du_pct"] == pytest.approx(1.13, abs=0.01)
        assert r["critere"] == "Section minimale d'usage"
        assert r["statut"] == "conforme"

    def test_borne_22_kw_triphasee(self):
        etude = etude_irve("22 kW — 32 A triphasé", longueur_m=25.0, pose="C")
        r = etude["resultat"]
        assert etude["entree"]["tension"] == "400 V — Triphasé"
        assert r["section_mm2"] == 10
        assert r["in_a"] == 32
        assert r["du_pct"] == pytest.approx(0.77, abs=0.01)

    def test_longueur_tres_grande_non_conforme(self):
        etude = etude_irve("3,7 kW — 16 A monophasé", longueur_m=5000.0, pose="A", circuits_groupes=4, temperature_c=45.0)
        r = etude["resultat"]
        assert r["statut"] == "non_conforme"
        assert r["section_mm2"] == 300
        assert any("Chute de tension" in m for m in r["messages"])

    def test_presets_complets(self):
        assert len(IRVE_PRESETS) == 4
        for preset in IRVE_PRESETS:
            etude = etude_irve(preset, longueur_m=15.0)
            assert etude["resultat"]["section_mm2"] >= 10

    def test_preset_inconnu(self):
        with pytest.raises(ValueError):
            etude_irve("50 kW")


class TestConversions:
    def test_puissance_vers_courant_triphase(self):
        res = puissance_vers_courant(10.0, "400 V — Triphasé", 0.85)
        assert res["courant_a"] == pytest.approx(16.98, abs=0.01)
        assert res["s_kva"] == pytest.approx(11.7647, abs=1e-3)
        assert res["q_kvar"] == pytest.approx(6.1974, abs=1e-3)
        assert res["tension_v"] == 400.0

    def test_puissance_vers_courant_monophase(self):
        res = puissance_vers_courant(10.0, "230 V — Monophasé", 0.85)
        assert res["courant_a"] == pytest.approx(51.15, abs=0.01)
        assert res["tension_v"] == 230.0

    def test_puissance_vers_courant_cos_un(self):
        res = puissance_vers_courant(2.3, "230 V — Monophasé", 1.0)
        assert res["courant_a"] == pytest.approx(10.0)
        assert res["q_kvar"] == pytest.approx(0.0, abs=1e-9)

    def test_puissance_vers_courant_invalide(self):
        with pytest.raises(ValueError):
            puissance_vers_courant(-1.0, "230 V — Monophasé", 0.9)
        with pytest.raises(ValueError):
            puissance_vers_courant(1.0, "230 V — Monophasé", 0.0)

    def test_constantes_et_table_awg(self):
        assert CV_VERS_KW == pytest.approx(0.7355)
        assert BTU_H_VERS_W == pytest.approx(0.29307)
        assert AWG_VERS_MM2["14 AWG"] == pytest.approx(2.08)
        assert AWG_VERS_MM2["4/0 AWG"] == pytest.approx(107.0)
        valeurs = list(AWG_VERS_MM2.values())
        assert valeurs == sorted(valeurs)

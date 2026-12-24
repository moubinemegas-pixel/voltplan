"""Tests du bilan de puissance (circuits, coefficients, foisonnement)."""

from __future__ import annotations

import pytest

from core.cable import TENSIONS
from core.demo import exemple_projet
from core.load import (
    KU_DEFAUT,
    calibre_estime_circuit,
    courant_estime,
    bilan_global,
    nouveau_circuit,
    normaliser_circuit,
    puissance_absorbee,
    puissance_installee,
    repartition_par_type,
    resume_tableau,
)


class TestCircuits:
    def test_nouveau_circuit_valeurs_par_defaut(self):
        c = nouveau_circuit("Éclairage séjour", "Éclairage", 8, 45.0)
        assert c["nom"] == "Éclairage séjour"
        assert c["quantite"] == 8
        assert c["puissance_w"] == 45.0
        assert c["ku"] == KU_DEFAUT["Éclairage"] == 1.0
        assert len(c["id"]) == 8

    def test_nouveau_circuit_bornes(self):
        c = nouveau_circuit("  ", "Type inconnu", 0, -50, ku=5)
        assert c["nom"] == "Circuit"
        assert c["type"] == "Divers"
        assert c["quantite"] == 1
        assert c["puissance_w"] == 0.0
        assert c["ku"] == 1.0
        c2 = nouveau_circuit("Prise", "Prises de courant", 1, 100, ku=0.0)
        assert c2["ku"] == 0.05

    def test_normaliser_circuit_tolere_des_donnees_abimees(self):
        c = normaliser_circuit({"nom": "X", "type": "Inconnu", "quantite": "abc", "puissance_w": "12.5", "ku": "zz"})
        assert c["type"] == "Divers"
        assert c["quantite"] == 1
        assert c["puissance_w"] == 12.5
        assert c["ku"] == KU_DEFAUT["Divers"]
        assert c["id"]

    def test_puissances(self):
        c = nouveau_circuit("Radiateurs", "Chauffage électrique", 4, 1000.0, ku=0.75)
        assert puissance_installee(c) == 4000.0
        assert puissance_absorbee(c) == 3000.0

    def test_resume_tableau(self):
        circuits = [
            nouveau_circuit("A", "Éclairage", 10, 40.0),
            nouveau_circuit("B", "Prises de courant", 6, 150.0),
        ]
        r = resume_tableau(circuits)
        assert r["nb_circuits"] == 2
        assert r["nb_departs"] == 16
        assert r["p_installee_w"] == pytest.approx(1300.0)
        # 10×40×1,0 + 6×150×0,5 = 400 + 450
        assert r["p_absorbe_w"] == pytest.approx(850.0)


class TestCalibreEstime:
    def test_plancher_eclairage(self):
        est = calibre_estime_circuit(nouveau_circuit("Éclairage", "Éclairage", 1, 45.0))
        assert est["calibre_a"] == 10.0
        assert est["poles"] == "2P"
        assert est["tension"] == "230 V — Monophasé"

    def test_plancher_prises(self):
        est = calibre_estime_circuit(nouveau_circuit("Prises", "Prises de courant", 1, 100.0))
        assert est["calibre_a"] == 16.0

    def test_regime_triphase_au_dela_de_4600_w(self):
        est = calibre_estime_circuit(nouveau_circuit("IRVE", "IRVE (recharge VE)", 1, 7360.0))
        assert est["tension"] == "400 V — Triphasé"
        assert est["poles"] == "4P"
        # 7360 W / (√3 × 400) = 10,62 A → calibre normalisé 16 A
        assert est["calibre_a"] == 16.0

    def test_cuisson_plancher_20_a(self):
        est = calibre_estime_circuit(nouveau_circuit("Plaque", "Cuisson", 1, 2000.0))
        assert est["calibre_a"] == 20.0


class TestBilan:
    def test_courant_estime(self):
        assert courant_estime(2300.0, "230 V — Monophasé", 1.0) == pytest.approx(10.0)
        assert courant_estime(0.0, "230 V — Monophasé", 1.0) == 0.0
        assert courant_estime(1000.0, "230 V — Monophasé", 0.0) == 0.0
        tri = courant_estime(400 * 1.7320508075688772 * 10, "400 V — Triphasé", 1.0)
        assert tri == pytest.approx(10.0)

    def test_bilan_projet_exemple(self):
        projet = exemple_projet()
        b = bilan_global(projet["tableaux"], ks=0.8, cos_phi=0.85, tension="400 V — Triphasé")
        assert b["p_installee_w"] == pytest.approx(56760.0)
        assert b["p_absorbe_w"] == pytest.approx(47555.0)
        assert b["p_appelee_w"] == pytest.approx(38044.0)
        assert b["s_kva"] == pytest.approx(44.758, abs=0.01)
        assert b["i_pointe_a"] == pytest.approx(64.60, abs=0.02)
        assert b["calibre_principal_a"] == 80.0
        noms = [l["tableau"] for l in b["tableaux"]]
        assert noms == ["TGBT", "TD RDC", "TD Étage"]
        assert sum(l["part_pct"] for l in b["tableaux"]) == pytest.approx(100.0)
        tgbt = b["tableaux"][0]
        assert tgbt["nb_circuits"] == 4
        assert tgbt["nb_departs"] == 16
        assert tgbt["part_pct"] == pytest.approx(59.4, abs=0.1)

    def test_effet_des_coefficients(self):
        projet = exemple_projet()
        bas = bilan_global(projet["tableaux"], ks=0.5, cos_phi=0.9, tension="400 V — Triphasé")
        haut = bilan_global(projet["tableaux"], ks=1.0, cos_phi=0.9, tension="400 V — Triphasé")
        assert haut["p_appelee_w"] == pytest.approx(2 * bas["p_appelee_w"])
        assert haut["i_pointe_a"] == pytest.approx(2 * bas["i_pointe_a"])
        mono = bilan_global(projet["tableaux"], ks=0.8, cos_phi=0.85, tension="230 V — Monophasé")
        tri = bilan_global(projet["tableaux"], ks=0.8, cos_phi=0.85, tension="400 V — Triphasé")
        # Même puissance appelée : le courant monophasé est plus élevé dans le rapport √3 × 400 / 230.
        assert mono["p_appelee_w"] == pytest.approx(tri["p_appelee_w"])
        assert mono["i_pointe_a"] == pytest.approx(tri["i_pointe_a"] * 3 ** 0.5 * 400 / 230, rel=1e-3)
        assert TENSIONS["230 V — Monophasé"]["v"] == 230.0

    def test_bilan_vide(self):
        b = bilan_global({}, 0.8, 0.85, "400 V — Triphasé")
        assert b["p_appelee_w"] == 0.0
        assert b["s_kva"] == 0.0
        assert b["i_pointe_a"] == 0.0
        assert b["calibre_principal_a"] is None

    def test_tableau_vide_dans_bilan(self):
        b = bilan_global({"TGBT": [], "TD": [nouveau_circuit("X", "Éclairage", 2, 100)]}, 0.8, 0.85)
        parts = {l["tableau"]: l["part_pct"] for l in b["tableaux"]}
        assert parts["TGBT"] == 0.0
        assert parts["TD"] == pytest.approx(100.0)

    def test_repartition_par_type(self):
        projet = exemple_projet()
        rep = repartition_par_type(projet["tableaux"])
        assert sum(r["part_pct"] for r in rep) == pytest.approx(100.0)
        assert rep == sorted(rep, key=lambda r: r["p_absorbe_w"], reverse=True)
        assert sum(r["p_absorbe_w"] for r in rep) == pytest.approx(47555.0)
        assert repartition_par_type({}) == []

"""Tests de la nomenclature et du devis."""

from __future__ import annotations

import pandas as pd
import pytest

from core.demo import exemple_projet
from core.quote import (
    COLONNES_DEVIS,
    ajouter_ligne_libre,
    calculer_totaux,
    construire_devis,
    designation_existe,
    enregistrer_modifications,
    lignes_automatiques,
    lignes_manuel,
    reinitialiser_modifications,
    supprimer_ligne_libre,
)
from core.storage import nouveau_projet


class TestDevisAutomatique:
    def test_projet_vide(self):
        d = construire_devis(nouveau_projet())
        assert d["df"].empty
        assert list(d["df"].columns) == COLONNES_DEVIS
        assert d["nb_auto"] == 0 and d["nb_libres"] == 0
        assert d["totaux"]["brut_ht"] == 0.0
        assert d["totaux"]["ttc"] == 0.0

    def test_devis_projet_exemple(self):
        projet = exemple_projet()
        d = construire_devis(projet)
        assert len(d["df"]) == 17
        assert d["nb_auto"] == 17 and d["nb_libres"] == 0
        assert list(d["df"].columns) == COLONNES_DEVIS
        assert d["df"]["Quantité"].gt(0).all()
        assert d["df"]["PU HT"].gt(0).all()
        assert d["totaux"]["brut_ht"] == pytest.approx(341820.0)
        assert d["totaux"]["net_ht"] == pytest.approx(341820.0)
        assert d["totaux"]["tva"] == pytest.approx(68364.0)
        assert d["totaux"]["ttc"] == pytest.approx(410184.0)

    def test_agregation_des_lignes_identiques(self):
        projet = exemple_projet()
        lignes = lignes_automatiques(projet)
        designations = [l["designation"] for l in lignes]
        assert len(designations) == len(set(designations))
        # 4 disjoncteurs tétrapolaires 16 A : 2 issus de câbles (Départ TD RDC, TD Étage) + 2 estimés
        disj = [l for l in lignes if l["designation"] == "Disjoncteur 16 A — 4P"][0]
        assert disj["quantite"] == 2.0
        assert disj["prix"] == pytest.approx(1920.0 * 1.85)

    def test_cables_et_bilan_alimentent_le_devis(self):
        projet = nouveau_projet()
        d0 = construire_devis(projet)
        assert d0["df"].empty
        ajouter_ligne_libre(projet, "Main d'œuvre", "Main d'œuvre", "h", 10, 120)
        d1 = construire_devis(projet)
        assert len(d1["df"]) == 1
        assert d1["nb_libres"] == 1
        assert d1["totaux"]["brut_ht"] == pytest.approx(1200.0)


class TestTotaux:
    def test_remise_et_tva(self):
        df = pd.DataFrame(
            {"Catégorie": ["A", "B"], "Désignation": ["x", "y"], "Unité": ["U", "U"], "Quantité": [2.0, 3.0], "PU HT": [100.0, 50.0]}
        )
        t = calculer_totaux(df, remise_pct=10.0, tva_pct=20.0)
        assert t["brut_ht"] == 350.0
        assert t["remise"] == 35.0
        assert t["net_ht"] == 315.0
        assert t["tva"] == 63.0
        assert t["ttc"] == 378.0

    def test_bornes_des_taux_et_valeurs_abimees(self):
        df = pd.DataFrame({"Quantité": [-5.0, "abc"], "PU HT": [10.0, 20.0]})
        t = calculer_totaux(df, remise_pct=200, tva_pct=-10)
        assert t["brut_ht"] == 0.0
        assert t["remise_pct"] == 100.0
        assert t["tva_pct"] == 0.0

    def test_totaux_vides(self):
        t = calculer_totaux(pd.DataFrame(columns=COLONNES_DEVIS))
        assert t == {
            "brut_ht": 0.0, "remise_pct": 0.0, "remise": 0.0, "net_ht": 0.0,
            "tva_pct": 20.0, "tva": 0.0, "ttc": 0.0,
        }


class TestModifications:
    def test_override_quantite_et_prix(self):
        projet = exemple_projet()
        d = construire_devis(projet)
        edite = d["df"].copy()
        edite.loc[0, "Quantité"] = 30.0
        edite.loc[0, "PU HT"] = 50.0
        enregistrer_modifications(projet, d["base_df"], edite)

        overrides = projet["devis"]["overrides"]
        designation = d["df"].loc[0, "Désignation"]
        assert overrides == {designation: {"quantite": 30.0, "prix": 50.0}}

        d2 = construire_devis(projet)
        assert d2["df"].loc[0, "Quantité"] == 30.0
        assert d2["df"].loc[0, "PU HT"] == 50.0
        # Le brut augmente de 8 m × 3,0 + 30 m × 3,0 … vérification directe :
        attendu = d["totaux"]["brut_ht"] - 22 * 2820.0 + 30 * 50.0
        assert d2["totaux"]["brut_ht"] == pytest.approx(attendu)

    def test_override_seulement_si_ecart(self):
        projet = exemple_projet()
        d = construire_devis(projet)
        enregistrer_modifications(projet, d["base_df"], d["df"])
        assert projet["devis"]["overrides"] == {}

    def test_override_survit_aux_evolutions_du_projet(self):
        projet = exemple_projet()
        d = construire_devis(projet)
        edite = d["df"].copy()
        designation = d["df"].loc[3, "Désignation"]  # câble 10 mm², 18 m
        edite.loc[3, "Quantité"] = 25.0
        enregistrer_modifications(projet, d["base_df"], edite)

        # Le projet évolue : un autre câble 10 mm² est ajouté (même désignation agrégée)
        projet["cables"].append(dict(projet["cables"][2]))
        d2 = construire_devis(projet)
        ligne = d2["df"][d2["df"]["Désignation"] == designation].iloc[0]
        assert ligne["Quantité"] == 25.0  # l'ajustement manuel reste appliqué

    def test_reinitialiser_modifications(self):
        projet = exemple_projet()
        d = construire_devis(projet)
        edite = d["df"].copy()
        edite.loc[0, "PU HT"] = 999.0
        enregistrer_modifications(projet, d["base_df"], edite)
        assert projet["devis"]["overrides"]
        reinitialiser_modifications(projet)
        assert projet["devis"]["overrides"] == {}
        d2 = construire_devis(projet)
        assert d2["df"].loc[0, "PU HT"] == d["df"].loc[0, "PU HT"]

    def test_remise_et_tva_du_projet(self):
        projet = exemple_projet()
        projet["reglages"]["remise_pct"] = 5.0
        projet["infos"]["tva"] = 14.0
        d = construire_devis(projet)
        brut = 341820.0
        net = brut * 0.95
        assert d["totaux"]["remise"] == pytest.approx(brut * 0.05)
        assert d["totaux"]["net_ht"] == pytest.approx(net)
        assert d["totaux"]["ttc"] == pytest.approx(net * 1.14)


class TestLignesLibres:
    def test_ajout_et_doublon(self):
        projet = nouveau_projet()
        assert ajouter_ligne_libre(projet, "  Main d'œuvre de pose  ", "Main d'œuvre", "h", 12, 90) is True
        assert designation_existe(projet, "main d'œuvre de pose")
        assert ajouter_ligne_libre(projet, "Main d'œuvre de pose", "Main d'œuvre", "h", 5, 100) is False
        assert ajouter_ligne_libre(projet, "   ") is False
        libres = lignes_manuel(projet)
        assert len(libres) == 1
        assert libres[0]["designation"] == "Main d'œuvre de pose"
        assert libres[0]["quantite"] == 12.0 and libres[0]["prix"] == 90.0
        d = construire_devis(projet)
        assert d["nb_libres"] == 1 and len(d["df"]) == 1

    def test_doublon_avec_ligne_automatique(self):
        projet = exemple_projet()
        designation = construire_devis(projet)["df"].loc[0, "Désignation"]
        assert designation_existe(projet, designation.upper())
        assert ajouter_ligne_libre(projet, designation) is False

    def test_suppression(self):
        projet = nouveau_projet()
        ajouter_ligne_libre(projet, "Transport du matériel", "Transport", "forfait", 1, 450)
        ajouter_ligne_libre(projet, "Études d'exécution", "Études & ingénierie", "forfait", 1, 2500)
        assert supprimer_ligne_libre(projet, "Transport du matériel") is True
        assert supprimer_ligne_libre(projet, "Inexistante") is False
        restantes = lignes_manuel(projet)
        assert [l["designation"] for l in restantes] == ["Études d'exécution"]

    def test_suppression_efface_aussi_l_override(self):
        projet = nouveau_projet()
        ajouter_ligne_libre(projet, "Forfait pose", "Main d'œuvre", "forfait", 1, 1000)
        projet["devis"]["overrides"]["Forfait pose"] = {"prix": 1200.0}
        supprimer_ligne_libre(projet, "Forfait pose")
        assert "Forfait pose" not in projet["devis"]["overrides"]

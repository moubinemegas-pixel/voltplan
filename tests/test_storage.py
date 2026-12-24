"""Tests du modèle de projet : création, normalisation, import / export JSON."""

from __future__ import annotations

import json

import pytest

from core import config
from core.demo import exemple_projet
from core.storage import (
    copie_projet,
    date_du_jour,
    deserialiser_projet,
    nom_fichier_sur,
    normaliser_cable,
    normaliser_projet,
    nouveau_projet,
    serialiser_projet,
)


class TestNouveauProjet:
    def test_structure(self):
        p = nouveau_projet("Mon projet")
        assert p["version"] == config.SCHEMA_VERSION
        assert p["infos"]["nom"] == "Mon projet"
        assert p["infos"]["tva"] == 20.0
        assert p["infos"]["date"] == date_du_jour()
        assert p["cables"] == []
        assert p["tableaux"] == {}
        assert p["reglages"] == {"ks": 0.8, "cos_phi": 0.85, "tension_generale": "400 V — Triphasé", "remise_pct": 0.0}
        assert p["devis"] == {"overrides": {}, "lignes": []}

    def test_copie_profonde(self):
        p = nouveau_projet()
        q = copie_projet(p)
        q["infos"]["nom"] = "Autre"
        q["tableaux"]["TGBT"] = []
        assert p["infos"]["nom"] == "Nouveau projet"
        assert p["tableaux"] == {}


class TestAllerRetourJSON:
    def test_roundtrip_projet_exemple(self):
        projet = exemple_projet()
        projet["reglages"]["remise_pct"] = 5.0
        projet["devis"]["overrides"] = {"Disjoncteur 16 A — 4P": {"quantite": 5.0}}
        projet["devis"]["lignes"] = [
            {"categorie": "Main d'œuvre", "designation": "Pose", "unite": "h", "quantite": 10.0, "prix": 90.0}
        ]
        texte = serialiser_projet(projet)
        assert "Résidence Les Oliviers" in texte  # accents conservés (ensure_ascii=False)
        assert json.loads(texte)["infos"]["nom"] == projet["infos"]["nom"]

        recharge = deserialiser_projet(texte)
        assert recharge["infos"] == projet["infos"]
        assert recharge["reglages"] == projet["reglages"]
        assert recharge["devis"] == projet["devis"]
        assert len(recharge["cables"]) == len(projet["cables"])
        assert recharge["cables"][0]["resultat"]["section_mm2"] == projet["cables"][0]["resultat"]["section_mm2"]
        assert list(recharge["tableaux"]) == ["TGBT", "TD RDC", "TD Étage"]
        assert len(recharge["tableaux"]["TGBT"]) == 4
        assert recharge["tableaux"]["TGBT"][0]["ku"] == 0.8  # type "Divers"
        assert recharge["version"] == config.SCHEMA_VERSION

    def test_accepte_les_octets_avec_bom(self):
        texte = serialiser_projet(nouveau_projet("BOM"))
        recharge = deserialiser_projet(b"\xef\xbb\xbf" + texte.encode("utf-8"))
        assert recharge["infos"]["nom"] == "BOM"

    def test_entree_invalide(self):
        for contenu in ("", "{", "[]", "123", '"texte"'):
            with pytest.raises(ValueError):
                deserialiser_projet(contenu)
        with pytest.raises(ValueError):
            deserialiser_projet(b"\xff\xfe\x00\x01")
        with pytest.raises(ValueError):
            normaliser_projet({"autre": 1})


class TestNormalisation:
    def test_champs_manquants_completes(self):
        p = normaliser_projet({"infos": {"nom": "  Projet importé  "}})
        assert p["infos"]["nom"] == "Projet importé"
        assert p["infos"]["tva"] == 20.0
        assert p["reglages"]["ks"] == 0.8
        assert p["reglages"]["tension_generale"] == "400 V — Triphasé"
        assert p["cables"] == [] and p["tableaux"] == {}

    def test_reglages_hors_bornes(self):
        p = normaliser_projet(
            {
                "reglages": {"ks": 5, "cos_phi": 0.1, "tension_generale": "12 V", "remise_pct": -3},
                "infos": {"tva": 500},
            }
        )
        assert p["reglages"]["ks"] == 1.0
        assert p["reglages"]["cos_phi"] == 0.5
        assert p["reglages"]["remise_pct"] == 0.0
        assert p["reglages"]["tension_generale"] == "400 V — Triphasé"
        assert p["infos"]["tva"] == 100.0

    def test_cables_corrompus_ignores(self):
        p = normaliser_projet(
            {
                "cables": [
                    "pas un dict",
                    {"entree": "x"},
                    {
                        "entree": {"repere": "OK", "tension": "230 V — Monophasé", "puissance_w": 1000, "longueur_m": 10},
                        "resultat": {"section_mm2": 2.5, "in_a": 10, "statut": "conforme", "messages": []},
                    },
                ]
            }
        )
        assert len(p["cables"]) == 1
        cable = p["cables"][0]
        assert cable["entree"]["repere"] == "OK"
        assert cable["entree"]["tableau"] == "TGBT"
        assert cable["entree"]["pose"] == "C"
        assert cable["resultat"]["section_mm2"] == 2.5
        assert cable["resultat"]["in_a"] == 10.0
        assert cable["resultat"]["statut"] == "conforme"

    def test_cable_resultat_incoherent(self):
        assert normaliser_cable({"entree": {}, "resultat": {"section_mm2": "épais", "messages": "non"}}) is None
        cable = normaliser_cable(
            {"entree": {"tension": "??", "pose": "??", "application": "??", "type_cable": "??"},
             "resultat": {"section_mm2": 4, "in_a": None, "statut": "bizarre", "messages": ["a", 3]}}
        )
        assert cable["entree"]["tension"] == "400 V — Triphasé"
        assert cable["entree"]["pose"] == "C"
        assert cable["resultat"]["in_a"] is None
        assert cable["resultat"]["statut"] == "non_conforme"
        assert cable["resultat"]["messages"] == ["a"]

    def test_ancien_format_tableaux_en_liste(self):
        p = normaliser_projet(
            {
                "tableaux": [
                    {"nom": "TGBT", "circuits": [{"nom": "Éclairage", "type": "Éclairage", "quantite": 3, "puissance_w": 60, "ku": 1}]},
                    {"nom": "Vide"},
                    "invalide",
                ]
            }
        )
        assert list(p["tableaux"]) == ["TGBT", "Vide"]
        assert p["tableaux"]["TGBT"][0]["nom"] == "Éclairage"
        assert p["tableaux"]["TGBT"][0]["quantite"] == 3
        assert p["tableaux"]["Vide"] == []

    def test_devis_normalise(self):
        p = normaliser_projet(
            {
                "devis": {
                    "overrides": {"A": {"quantite": "x", "prix": 12.5}, "B": "nope", "C": {}},
                    "lignes": [
                        {"designation": "  Pose  ", "categorie": "Main d'œuvre", "unite": "h", "quantite": -5, "prix": "abc"},
                        {"designation": "   "},
                        "invalide",
                    ],
                }
            }
        )
        assert p["devis"]["overrides"] == {"A": {"prix": 12.5}}
        assert len(p["devis"]["lignes"]) == 1
        ligne = p["devis"]["lignes"][0]
        assert ligne["designation"] == "Pose"
        assert ligne["quantite"] == 0.0
        assert ligne["prix"] == 0.0


class TestNomFichier:
    @pytest.mark.parametrize(
        "nom, attendu",
        [
            ("Résidence Les Oliviers — R+2", "Residence_Les_Oliviers_R_2"),
            ("projet", "projet"),
            ("", "projet"),
            ("///", "projet"),
            ("a" * 100, "a" * 60),
        ],
    )
    def test_nom_fichier_sur(self, nom, attendu):
        assert nom_fichier_sur(nom) == attendu

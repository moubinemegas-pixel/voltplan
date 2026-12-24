"""Modele de projet : creation, normalisation, import / export JSON."""

from __future__ import annotations

import copy
import datetime
import json
import re
import unicodedata
import uuid
from typing import Any

from . import config
from .cable import APPLICATIONS, POSES, TENSIONS, TYPES_CABLES, STATUT_CONFORME
from .load import TENSION_GENERALE_DEFAUT, normaliser_circuit


def date_du_jour() -> str:
    """Date courante au format ISO (AAAA-MM-JJ)."""
    return datetime.date.today().isoformat()


def nouveau_projet(nom: str = "Nouveau projet") -> dict[str, Any]:
    """Structure de projet vide et valide."""
    return {
        "version": config.SCHEMA_VERSION,
        "infos": {
            "nom": nom,
            "client": "",
            "reference": "",
            "auteur": "",
            "date": date_du_jour(),
            "tva": 20.0,
        },
        "cables": [],
        "tableaux": {},
        "reglages": {
            "ks": 0.8,
            "cos_phi": 0.85,
            "tension_generale": TENSION_GENERALE_DEFAUT,
            "remise_pct": 0.0,
        },
        "devis": {"overrides": {}, "lignes": []},
    }


def _float(valeur: Any, defaut: float, minimum: float | None = None, maximum: float | None = None) -> float:
    try:
        resultat = float(valeur)
    except (TypeError, ValueError):
        resultat = defaut
    if minimum is not None:
        resultat = max(minimum, resultat)
    if maximum is not None:
        resultat = min(maximum, resultat)
    return resultat


def _str(valeur: Any, defaut: str = "") -> str:
    if valeur is None:
        return defaut
    return str(valeur)


def normaliser_cable(brut: Any) -> dict[str, Any] | None:
    """Valide et normalise une entree du carnet de cables."""
    if not isinstance(brut, dict):
        return None
    entree = brut.get("entree")
    resultat = brut.get("resultat")
    if not isinstance(entree, dict) or not isinstance(resultat, dict):
        return None
    try:
        tension = entree.get("tension") if entree.get("tension") in TENSIONS else "400 V — Triphasé"
        pose = entree.get("pose") if entree.get("pose") in POSES else "C"
        application = (
            entree.get("application") if entree.get("application") in APPLICATIONS else "Autre / divers"
        )
        type_cable = (
            entree.get("type_cable") if entree.get("type_cable") in TYPES_CABLES else "U-1000 R2V (PR)"
        )
        entree_norm = {
            "tableau": _str(entree.get("tableau"), "TGBT").strip() or "TGBT",
            "repere": _str(entree.get("repere"), "Départ").strip() or "Départ",
            "tension": tension,
            "puissance_w": _float(entree.get("puissance_w"), 0.0, 0.0),
            "cos_phi": _float(entree.get("cos_phi"), 0.85, 0.1, 1.0),
            "longueur_m": _float(entree.get("longueur_m"), 1.0, 0.01),
            "materiau": entree.get("materiau") if entree.get("materiau") in ("Cuivre", "Aluminium") else "Cuivre",
            "type_cable": type_cable,
            "pose": pose,
            "application": application,
            "temperature_c": _float(entree.get("temperature_c"), 30.0, 0.0, 80.0),
            "circuits_groupes": int(_float(entree.get("circuits_groupes"), 1, 1, 100)),
            "icc_ka": _float(entree.get("icc_ka"), 0.0, 0.0),
            "duree_coupure_s": _float(entree.get("duree_coupure_s"), 0.2, 0.001),
        }
        try:
            section = float(resultat.get("section_mm2"))
        except (TypeError, ValueError):
            return None
        if not (section > 0) or section != section or section == float("inf"):
            return None  # section absente ou aberrante : l'entree est ignoree

        resultat_norm = dict(resultat)
        resultat_norm["section_mm2"] = section
        resultat_norm["in_a"] = (
            _float(resultat.get("in_a"), 0.0, 0.0) if resultat.get("in_a") is not None else None
        )
        resultat_norm["ib_a"] = _float(resultat.get("ib_a"), 0.0, 0.0)
        resultat_norm["iz_corrigee_a"] = _float(resultat.get("iz_corrigee_a"), 0.0, 0.0)
        resultat_norm["du_pct"] = _float(resultat.get("du_pct"), 0.0, 0.0)
        resultat_norm["du_max_pct"] = _float(resultat.get("du_max_pct"), 5.0, 0.0)
        resultat_norm["statut"] = (
            STATUT_CONFORME if resultat.get("statut") == STATUT_CONFORME else "non_conforme"
        )
        messages = resultat.get("messages", [])
        if isinstance(messages, str):
            messages = [messages]
        if not isinstance(messages, (list, tuple)):
            messages = []
        resultat_norm["messages"] = [str(m) for m in messages if isinstance(m, str)]
        resultat_norm["critere"] = _str(resultat.get("critere"), "")
        return {
            "id": _str(brut.get("id")) or uuid.uuid4().hex[:8],
            "entree": entree_norm,
            "resultat": resultat_norm,
        }
    except (TypeError, ValueError):
        return None


def normaliser_projet(brut: Any) -> dict[str, Any]:
    """Normalise un projet importe (JSON) en completant les champs manquants."""
    if not isinstance(brut, dict):
        raise ValueError("Le fichier ne contient pas un projet valide.")
    if not any(cle in brut for cle in ("infos", "cables", "tableaux", "reglages", "devis")):
        raise ValueError("Format de projet non reconnu.")

    projet = nouveau_projet()
    infos = brut.get("infos") if isinstance(brut.get("infos"), dict) else {}
    projet["infos"] = {
        "nom": _str(infos.get("nom"), "Projet importé").strip() or "Projet importé",
        "client": _str(infos.get("client"), ""),
        "reference": _str(infos.get("reference"), ""),
        "auteur": _str(infos.get("auteur"), ""),
        "date": _str(infos.get("date"), date_du_jour()),
        "tva": _float(infos.get("tva"), 20.0, 0.0, 100.0),
    }

    cables: list[dict[str, Any]] = []
    if isinstance(brut.get("cables"), list):
        for item in brut["cables"]:
            cable = normaliser_cable(item)
            if cable is not None:
                cables.append(cable)
    projet["cables"] = cables

    tableaux: dict[str, list[dict[str, Any]]] = {}
    if isinstance(brut.get("tableaux"), dict):
        for nom, circuits in brut["tableaux"].items():
            nom_propre = _str(nom, "Tableau").strip() or "Tableau"
            liste: list[dict[str, Any]] = []
            if isinstance(circuits, list):
                for circuit in circuits:
                    if isinstance(circuit, dict):
                        liste.append(normaliser_circuit(circuit))
            tableaux[nom_propre] = liste
    elif isinstance(brut.get("tableaux"), list):
        # Ancien format : liste de {nom: ..., circuits: [...]}.
        for bloc in brut["tableaux"]:
            if isinstance(bloc, dict) and bloc.get("nom"):
                circuits = bloc.get("circuits", bloc.get("circuits_liste", []))
                tableaux[_str(bloc["nom"]).strip() or "Tableau"] = [
                    normaliser_circuit(c) for c in circuits if isinstance(c, dict)
                ] if isinstance(circuits, list) else []
    projet["tableaux"] = tableaux

    reglages = brut.get("reglages") if isinstance(brut.get("reglages"), dict) else {}
    projet["reglages"] = {
        "ks": _float(reglages.get("ks"), 0.8, 0.1, 1.0),
        "cos_phi": _float(reglages.get("cos_phi"), 0.85, 0.5, 1.0),
        "tension_generale": (
            reglages.get("tension_generale")
            if reglages.get("tension_generale") in TENSIONS
            else TENSION_GENERALE_DEFAUT
        ),
        "remise_pct": _float(reglages.get("remise_pct"), 0.0, 0.0, 100.0),
    }

    devis_brut = brut.get("devis") if isinstance(brut.get("devis"), dict) else {}
    overrides: dict[str, dict[str, float]] = {}
    if isinstance(devis_brut.get("overrides"), dict):
        for designation, ov in devis_brut["overrides"].items():
            if not isinstance(ov, dict):
                continue
            propre: dict[str, float] = {}
            for cle in ("quantite", "prix"):
                if cle not in ov:
                    continue
                try:
                    valeur = float(ov.get(cle))
                except (TypeError, ValueError):
                    continue  # valeur illisible : l'ajustement est ignore
                if valeur != valeur or valeur in (float("inf"), float("-inf")):
                    continue
                propre[cle] = max(0.0, valeur)
            if propre:
                overrides[str(designation)] = propre
    lignes: list[dict[str, Any]] = []
    if isinstance(devis_brut.get("lignes"), list):
        for ligne in devis_brut["lignes"]:
            if not isinstance(ligne, dict):
                continue
            designation = _str(ligne.get("designation"), "").strip()
            if not designation:
                continue
            lignes.append(
                {
                    "categorie": _str(ligne.get("categorie"), "Autre"),
                    "designation": designation[:120],
                    "unite": _str(ligne.get("unite"), "U"),
                    "quantite": _float(ligne.get("quantite"), 1.0, 0.0),
                    "prix": _float(ligne.get("prix"), 0.0, 0.0),
                }
            )
    projet["devis"] = {"overrides": overrides, "lignes": lignes}
    projet["version"] = config.SCHEMA_VERSION
    return projet


def serialiser_projet(projet: dict[str, Any]) -> str:
    """Serialise le projet en JSON lisible (UTF-8)."""
    return json.dumps(projet, ensure_ascii=False, indent=2)


def deserialiser_projet(contenu: str | bytes) -> dict[str, Any]:
    """Lit un projet depuis un contenu JSON, avec messages d'erreur clairs."""
    if isinstance(contenu, bytes):
        try:
            contenu = contenu.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise ValueError("Le fichier n'est pas un texte UTF-8 valide.") from exc
    try:
        donnees = json.loads(contenu)
    except json.JSONDecodeError as exc:
        raise ValueError("Le fichier JSON est illisible ou corrompu.") from exc
    return normaliser_projet(donnees)


def nom_fichier_sur(nom: str, defaut: str = "projet") -> str:
    """Transforme un libelle en nom de fichier sans caracteres problematiques."""
    texte = unicodedata.normalize("NFKD", str(nom or "")).encode("ascii", "ignore").decode("ascii")
    texte = re.sub(r"[^A-Za-z0-9_-]+", "_", texte).strip("_")
    return texte[:60] or defaut


def copie_projet(projet: dict[str, Any]) -> dict[str, Any]:
    """Copie profonde d'un projet."""
    return copy.deepcopy(projet)

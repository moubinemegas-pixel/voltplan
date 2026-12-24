"""Nomenclature et devis : construction automatique des lignes et calcul des totaux."""

from __future__ import annotations

from typing import Any

import pandas as pd

from .cable import TENSIONS
from .load import calibre_estime_circuit
from .pricing import prix_cable_metre, prix_disjoncteur

COLONNES_DEVIS: list[str] = ["Catégorie", "Désignation", "Unité", "Quantité", "PU HT"]
CATEGORIES_LIBRES: list[str] = [
    "Main d'œuvre",
    "Fournitures diverses",
    "Transport",
    "Études & ingénierie",
    "Autre",
]
UNITES_LIBRES: list[str] = ["U", "m", "h", "forfait", "kg", "jour"]


def _agreger(lignes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Regroupe les lignes identiques (categorie, designation, unite)."""
    cumul: dict[tuple[str, str, str], dict[str, Any]] = {}
    for ligne in lignes:
        cle = (ligne["categorie"], ligne["designation"], ligne["unite"])
        if cle in cumul:
            cumul[cle]["quantite"] += float(ligne["quantite"])
        else:
            cumul[cle] = {
                "categorie": ligne["categorie"],
                "designation": ligne["designation"],
                "unite": ligne["unite"],
                "quantite": float(ligne["quantite"]),
                "prix": float(ligne["prix"]),
            }
    return list(cumul.values())


def lignes_automatiques(projet: dict[str, Any]) -> list[dict[str, Any]]:
    """Lignes issues du carnet de cables et du bilan de puissance."""
    lignes: list[dict[str, Any]] = []

    for cable in projet.get("cables", []):
        entree = cable.get("entree", {})
        resultat = cable.get("resultat", {})
        if not entree or not resultat:
            continue

        section = resultat.get("section_mm2")
        designation = f"Câble {entree.get('materiau', 'Cuivre')} {entree.get('type_cable', '')} — {section:g} mm²"
        lignes.append(
            {
                "categorie": "Câbles",
                "designation": designation,
                "unite": "m",
                "quantite": float(entree.get("longueur_m", 0.0)),
                "prix": prix_cable_metre(
                    entree.get("materiau", "Cuivre"),
                    entree.get("type_cable", ""),
                    float(section),
                ),
            }
        )

        calibre = resultat.get("in_a")
        if calibre:
            poles = TENSIONS.get(entree.get("tension", ""), {}).get("poles", "4P")
            lignes.append(
                {
                    "categorie": "Protections",
                    "designation": f"Disjoncteur {calibre:g} A — {poles}",
                    "unite": "U",
                    "quantite": 1.0,
                    "prix": prix_disjoncteur(calibre, poles),
                }
            )

    for tableau, circuits in projet.get("tableaux", {}).items():
        for circuit in circuits:
            est = calibre_estime_circuit(circuit)
            lignes.append(
                {
                    "categorie": "Protections",
                    "designation": f"Disjoncteur {est['calibre_a']:g} A — {est['poles']} (bilan)",
                    "unite": "U",
                    "quantite": float(circuit["quantite"]),
                    "prix": prix_disjoncteur(est["calibre_a"], est["poles"]),
                }
            )

    return _agreger(lignes)


def lignes_manuel(projet: dict[str, Any]) -> list[dict[str, Any]]:
    """Lignes libres ajoutees par l'utilisateur."""
    lignes: list[dict[str, Any]] = []
    for ligne in projet.get("devis", {}).get("lignes", []):
        lignes.append(
            {
                "categorie": str(ligne.get("categorie", "Autre")),
                "designation": str(ligne.get("designation", "")),
                "unite": str(ligne.get("unite", "U")),
                "quantite": float(ligne.get("quantite", 0.0)),
                "prix": float(ligne.get("prix", 0.0)),
            }
        )
    return lignes


def _en_dataframe(lignes: list[dict[str, Any]]) -> pd.DataFrame:
    df = pd.DataFrame(lignes, columns=["categorie", "designation", "unite", "quantite", "prix"])
    return df.rename(
        columns={
            "categorie": "Catégorie",
            "designation": "Désignation",
            "unite": "Unité",
            "quantite": "Quantité",
            "prix": "PU HT",
        }
    )


def calculer_totaux(df: pd.DataFrame, remise_pct: float = 0.0, tva_pct: float = 20.0) -> dict[str, float]:
    """Totaux du devis a partir des quantites et prix unitaires."""
    remise_pct = min(100.0, max(0.0, float(remise_pct)))
    tva_pct = min(100.0, max(0.0, float(tva_pct)))
    if df.empty:
        brut = 0.0
    else:
        quantites = pd.to_numeric(df["Quantité"], errors="coerce").fillna(0.0).clip(lower=0.0)
        prix = pd.to_numeric(df["PU HT"], errors="coerce").fillna(0.0).clip(lower=0.0)
        brut = float((quantites * prix).sum())
    remise = brut * remise_pct / 100.0
    net = brut - remise
    tva = net * tva_pct / 100.0
    return {
        "brut_ht": round(brut, 2),
        "remise_pct": remise_pct,
        "remise": round(remise, 2),
        "net_ht": round(net, 2),
        "tva_pct": tva_pct,
        "tva": round(tva, 2),
        "ttc": round(net + tva, 2),
    }


def construire_devis(projet: dict[str, Any]) -> dict[str, Any]:
    """Construit le devis complet : base (sans overrides), lignes affichees, totaux.

    Retourne un dictionnaire :
      base_df   : lignes automatiques + libres, aux valeurs d'origine ;
      df        : lignes apres application des modifications utilisateur (overrides) ;
      totaux    : totaux HT / remise / TVA / TTC ;
      nb_auto   : nombre de lignes automatiques ;
      nb_libres : nombre de lignes libres.
    """
    auto = lignes_automatiques(projet)
    libres = lignes_manuel(projet)
    base_df = _en_dataframe(auto + libres)

    reglages = projet.get("reglages", {})
    remise_pct = float(reglages.get("remise_pct", 0.0))
    tva_pct = float(projet.get("infos", {}).get("tva", 20.0))

    df = base_df.copy()
    overrides = projet.get("devis", {}).get("overrides", {})
    if not df.empty and overrides:
        for i, designation in df["Désignation"].items():
            ov = overrides.get(designation)
            if not isinstance(ov, dict):
                continue
            if "quantite" in ov:
                try:
                    df.at[i, "Quantité"] = max(0.0, float(ov["quantite"]))
                except (TypeError, ValueError):
                    pass
            if "prix" in ov:
                try:
                    df.at[i, "PU HT"] = max(0.0, float(ov["prix"]))
                except (TypeError, ValueError):
                    pass

    if not df.empty:
        df["Quantité"] = pd.to_numeric(df["Quantité"], errors="coerce").fillna(0.0).clip(lower=0.0)
        df["PU HT"] = pd.to_numeric(df["PU HT"], errors="coerce").fillna(0.0).clip(lower=0.0)

    totaux = calculer_totaux(df, remise_pct, tva_pct)
    return {
        "base_df": base_df,
        "df": df.reset_index(drop=True),
        "totaux": totaux,
        "nb_auto": len(auto),
        "nb_libres": len(libres),
    }


def enregistrer_modifications(
    projet: dict[str, Any], base_df: pd.DataFrame, df_edite: pd.DataFrame
) -> None:
    """Enregistre les ecarts entre les lignes editees et les lignes de base.

    Seuls les champs reellement modifies sont stockes, ce qui permet aux
    quantites calculees de continuer a se mettre a jour lorsque le projet evolue.
    """
    overrides: dict[str, dict[str, float]] = {}
    if base_df.empty or df_edite is None or df_edite.empty:
        projet.setdefault("devis", {})["overrides"] = overrides
        return

    base = base_df.drop_duplicates(subset=["Désignation"]).set_index("Désignation")
    for _, ligne in df_edite.iterrows():
        designation = ligne.get("Désignation")
        if designation not in base.index:
            continue
        ref = base.loc[designation]
        try:
            quantite = max(0.0, float(ligne.get("Quantité", ref["Quantité"])))
        except (TypeError, ValueError):
            quantite = float(ref["Quantité"])
        try:
            prix = max(0.0, float(ligne.get("PU HT", ref["PU HT"])))
        except (TypeError, ValueError):
            prix = float(ref["PU HT"])
        ov: dict[str, float] = {}
        if abs(quantite - float(ref["Quantité"])) > 1e-6:
            ov["quantite"] = round(quantite, 4)
        if abs(prix - float(ref["PU HT"])) > 1e-6:
            ov["prix"] = round(prix, 2)
        if ov:
            overrides[str(designation)] = ov
    projet.setdefault("devis", {})["overrides"] = overrides


def reinitialiser_modifications(projet: dict[str, Any]) -> None:
    """Efface toutes les modifications de quantites et de prix."""
    projet.setdefault("devis", {})["overrides"] = {}


def designation_existe(projet: dict[str, Any], designation: str) -> bool:
    """Indique si une designation est deja presente dans le devis."""
    cible = designation.strip().lower()
    if not cible:
        return True
    auto = lignes_automatiques(projet)
    libres = lignes_manuel(projet)
    return any(l["designation"].strip().lower() == cible for l in auto + libres)


def ajouter_ligne_libre(
    projet: dict[str, Any],
    designation: str,
    categorie: str = "Fournitures diverses",
    unite: str = "U",
    quantite: float = 1.0,
    prix: float = 0.0,
) -> bool:
    """Ajoute une ligne libre au devis. Retourne False si la designation existe deja."""
    designation = designation.strip()
    if not designation or designation_existe(projet, designation):
        return False
    projet.setdefault("devis", {}).setdefault("lignes", []).append(
        {
            "categorie": categorie,
            "designation": designation[:120],
            "unite": unite,
            "quantite": max(0.0, float(quantite)),
            "prix": max(0.0, float(prix)),
        }
    )
    projet.setdefault("devis", {}).setdefault("overrides", {}).pop(designation, None)
    return True


def supprimer_ligne_libre(projet: dict[str, Any], designation: str) -> bool:
    """Supprime une ligne libre par sa designation."""
    lignes = projet.setdefault("devis", {}).setdefault("lignes", [])
    avant = len(lignes)
    lignes[:] = [l for l in lignes if l.get("designation") != designation]
    projet.setdefault("devis", {}).setdefault("overrides", {}).pop(designation, None)
    return len(lignes) < avant

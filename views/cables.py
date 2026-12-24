"""Carnet de câbles : dimensionnement d'un départ et registre des départs calculés."""

from __future__ import annotations

import uuid
from typing import Any

import pandas as pd
import streamlit as st

from core import config, ui
from core.cable import (
    APPLICATIONS,
    MATERIAUX,
    POSES,
    SECTIONS_MM2,
    STATUT_CONFORME,
    TENSIONS,
    TYPES_CABLES,
    dimensionner_cable,
    libelle_tension,
)
from core.reporting import rapport_cables_pdf
from core.storage import nom_fichier_sur


def _entree_depuis_widgets(projet: dict[str, Any], rev: int = 0) -> dict[str, Any]:
    """Lit les widgets du formulaire et retourne l'entrée normalisée du départ."""
    tableaux_existants = [t for t in projet.get("tableaux", {}) if t]
    defaut_tableau = tableaux_existants[0] if tableaux_existants else "TGBT"

    c1, c2, c3 = st.columns([1.05, 1.08, 1.34])
    tableau = c1.text_input("Tableau d'origine", value=defaut_tableau, key=f"w_cab_{rev}_tableau")
    repere = c2.text_input("Repère du départ", value="", placeholder="Ex. Départ TD RDC", key=f"w_cab_{rev}_repere")
    tension = c3.selectbox(
        "Tension", list(TENSIONS.keys()), index=1, format_func=libelle_tension, key=f"w_cab_{rev}_tension"
    )

    d1, d2, d3 = st.columns([1.35, 1, 1])
    application = d1.selectbox(
        "Application (seuil ΔU et section min.)", list(APPLICATIONS.keys()), index=4, key=f"w_cab_{rev}_application"
    )
    puissance_kw = d2.number_input(
        "Puissance (kW)", min_value=0.0, max_value=5000.0, value=3.5, step=0.1, format="%.2f", key=f"w_cab_{rev}_puissance"
    )
    cos_phi = d3.number_input(
        "cos φ", min_value=0.3, max_value=1.0, value=0.85, step=0.01, format="%.2f", key=f"w_cab_{rev}_cos"
    )

    e1, e2, e3 = st.columns(3)
    longueur = e1.number_input(
        "Longueur (m)", min_value=0.5, max_value=5000.0, value=20.0, step=1.0, format="%.1f", key=f"w_cab_{rev}_longueur"
    )
    materiau = e2.selectbox("Conducteur", MATERIAUX, index=0, key=f"w_cab_{rev}_materiau")
    type_cable = e3.selectbox("Type de câble", list(TYPES_CABLES.keys()), index=0, key=f"w_cab_{rev}_type")

    f1, f2 = st.columns([1.4, 1])
    pose = f1.selectbox(
        "Mode de pose",
        list(POSES.keys()),
        index=2,
        format_func=lambda code: POSES[code]["label"],
        key=f"w_cab_{rev}_pose",
    )
    temperatures = [25, 30, 35, 40, 45, 50, 55, 60]
    temperature = f2.selectbox(
        "Température ambiante (°C)", temperatures, index=1,
        format_func=lambda t: f"{t} °C", key=f"w_cab_{rev}_temperature",
    )

    with st.expander("Options avancées — groupement, court-circuit", expanded=False):
        g1, g2, g3, g4 = st.columns(4)
        circuits_groupes = g1.number_input(
            "Circuits groupés", min_value=1, max_value=20, value=1, step=1, key=f"w_cab_{rev}_groupement",
            help="Nombre de circuits juxtaposés dans le même conduit ou chemin de câbles.",
        )
        icc_ka = g2.number_input(
            "Icc présumé (kA)", min_value=0.0, max_value=150.0, value=0.0, step=0.5, format="%.2f",
            key=f"w_cab_{rev}_icc", help="0 = vérification adiabatique non effectuée.",
        )
        duree = g3.selectbox(
            "Durée de coupure (s)", [0.01, 0.1, 0.2, 0.4, 1.0, 5.0], index=2,
            format_func=lambda d: f"{d:g} s", key=f"w_cab_{rev}_duree",
        )
        g4.markdown(
            '<div class="vp-note" style="margin-top:1.9rem">Le mode de pose et la lettre de la table '
            "de courant admissible sont détaillés dans la page « Guide & hypothèses ».</div>",
            unsafe_allow_html=True,
        )

    return {
        "tableau": (tableau or "").strip() or "TGBT",
        "repere": (repere or "").strip(),
        "tension": tension,
        "puissance_w": round(float(puissance_kw) * 1000.0, 2),
        "cos_phi": float(cos_phi),
        "longueur_m": float(longueur),
        "materiau": materiau,
        "type_cable": type_cable,
        "pose": pose,
        "application": application,
        "temperature_c": float(temperature),
        "circuits_groupes": int(circuits_groupes),
        "icc_ka": float(icc_ka),
        "duree_coupure_s": float(duree),
    }


def _resume_html(entree: dict[str, Any], res: dict[str, Any]) -> str:
    """Bloc HTML du résultat de dimensionnement en direct."""
    conforme = res["statut"] == STATUT_CONFORME
    classe = "" if conforme else " vp-res-danger"
    statut = ui.pastille("Conforme", "ok") if conforme else ui.pastille("Non conforme", "err")
    if conforme:
        sous = f"Critère déterminant : {ui.esc(res['critere'])}"
    else:
        sous = "Aucune section normalisée ne convient — voir les alertes ci-dessous"

    in_txt = f"{ui.fr_num(res['in_a'], 0)} A" if res.get("in_a") else "—"
    du_ok = res["du_pct"] <= res["du_max_pct"] + 1e-9
    du_classe = "" if du_ok else " vp-res-danger"
    iz_ok = res["in_a"] is not None and res["iz_corrigee_a"] >= (res["in_a"] or 0) - 1e-9

    detail = [
        ("Courant d'emploi Ib", f"{ui.fr_num(res['ib_a'], 2)} A"),
        ("Calibre de protection In", in_txt),
        ("Iz tableau ({})".format(ui.esc(entree["pose"])), f"{ui.fr_num(res['iz_table_a'], 1)} A"),
        ("k température", ui.fr_num(res["k_temp"], 3)),
        ("k groupement", ui.fr_num(res["k_groupement"], 2)),
        ("k matériau / monophasé", f"{ui.fr_num(res['k_materiau'], 2)} × {ui.fr_num(res['k_mono'], 2)}"),
        ("k total", ui.fr_num(res["k_total"], 3)),
        ("Iz corrigée", f"{ui.fr_num(res['iz_corrigee_a'], 1)} A"),
        ("Section min. d'usage", f"{ui.fr_num(res['s_min_mm2'], 1)} mm²"),
        ("Section min. adiabatique", f"{ui.fr_num(res['s_cc_mm2'], 2)} mm²" if entree["icc_ka"] > 0 else "non vérifiée"),
        ("Chute de tension max. admise", f"{ui.fr_num(res['du_max_pct'], 1)} %"),
        ("Longueur max. (critère ΔU)", f"{ui.fr_num(res['longueur_max_m'], 0)} m"),
    ]
    lignes = "".join(
        f'<tr><td>{cle}</td><td>{valeur}</td></tr>' for cle, valeur in detail
    )

    return (
        f'<div class="vp-res-groupe">'
        f'<div class="vp-res vp-res-principal{classe}"><span>Section retenue</span>'
        f'<b>{ui.fr_num(res["section_mm2"], 1) if res["section_mm2"] not in SECTIONS_MM2 else ui.fr_num(res["section_mm2"], 0)} mm²</b>'
        f'<small>{ui.esc(entree["materiau"])} · {ui.esc(entree["type_cable"])}</small></div>'
        f'<div class="vp-res"><span>Protection</span><b>{in_txt}</b><small>Ib = {ui.fr_num(res["ib_a"], 2)} A</small></div>'
        f'<div class="vp-res"><span>Iz corrigée</span><b>{ui.fr_num(res["iz_corrigee_a"], 1)} A</b>'
        f'<small>{"Iz ≥ In" if iz_ok else "Iz < In"} · k = {ui.fr_num(res["k_total"], 2)}</small></div>'
        f'<div class="vp-res{du_classe if not du_ok else ""}"><span>Chute de tension</span><b>{ui.fr_num(res["du_pct"], 2)} %</b>'
        f'<small>{ui.fr_num(res["du_volts"], 1)} V · max {ui.fr_num(res["du_max_pct"], 1)} %</small></div>'
        f'<div class="vp-res"><span>Statut</span><div style="margin-top:.35rem">{statut}</div>'
        f'<small>{sous}</small></div>'
        f'</div>'
        f'<div class="vp-sous-titre-section">Détail du calcul</div>'
        f'<table class="vp-detail-table">{lignes}</table>'
    )


def _tableau_departs(cables: list[dict[str, Any]]) -> pd.DataFrame:
    lignes = []
    for c in cables:
        e, r = c["entree"], c["resultat"]
        lignes.append(
            {
                "Tableau": e.get("tableau", ""),
                "Repère": e.get("repere", ""),
                "Tension": libelle_tension(e.get("tension", "")),
                "P (kW)": round(float(e.get("puissance_w", 0.0)) / 1000.0, 2),
                "L (m)": round(float(e.get("longueur_m", 0.0)), 1),
                "Section (mm²)": r.get("section_mm2"),
                "In (A)": r.get("in_a"),
                "Iz (A)": r.get("iz_corrigee_a"),
                "ΔU (%)": r.get("du_pct"),
                "ΔU max (%)": r.get("du_max_pct"),
                "Statut": "Conforme" if r.get("statut") == STATUT_CONFORME else "Non conforme",
                "Critère": r.get("critere", ""),
            }
        )
    return pd.DataFrame(lignes)


def afficher() -> None:
    projet = st.session_state["projet"]
    cables: list[dict[str, Any]] = projet.setdefault("cables", [])

    ui.page_entete(
        "Carnet de câbles",
        "Dimensionnement des départs selon la NF C 15-100 : courant admissible, chute de tension et court-circuit",
        "⚡",
        ui.pastille(f"{len(cables)} départ(s)", "teal") if cables else ui.pastille("Aucun départ", "neutral"),
    )

    colonne_gauche, colonne_droite = st.columns([1.12, 1], gap="large")

    with colonne_gauche:
        with st.container(border=True):
            ui.titre_carte(
                "Nouveau départ",
                "Renseignez les caractéristiques du départ : le résultat se met à jour en direct.",
                "＋",
            )
            form_rev = int(st.session_state.get("cab_form_rev", 0))
            entree = _entree_depuis_widgets(projet, form_rev)

    # Calcul en direct
    resultat: dict[str, Any] | None = None
    erreur: str | None = None
    if entree["puissance_w"] <= 0:
        erreur = "Renseignez une puissance strictement positive pour lancer le dimensionnement."
    else:
        try:
            resultat = dimensionner_cable(**{k: v for k, v in entree.items() if k not in ("tableau", "repere")})
        except ValueError as exc:
            erreur = str(exc)

    with colonne_droite:
        with st.container(border=True):
            ui.titre_carte("Résultat du dimensionnement", "Calcul conforme à la méthode NF C 15-100.", "◎")
            if resultat is None:
                st.warning(erreur or "Saisie incomplète.")
            else:
                st.markdown(_resume_html(entree, resultat), unsafe_allow_html=True)
                for message in resultat.get("messages", []):
                    st.error(message)
                if not entree["repere"]:
                    st.info("Donnez un repère au départ (ex. « Départ TD RDC ») pour l'enregistrer dans le carnet.")

                ajouter = st.button(
                    "Ajouter au carnet de câbles",
                    type="primary",
                    icon=":material/add:",
                    width="stretch",
                    disabled=not entree["repere"],
                    key="cab_ajouter",
                )
                if ajouter:
                    cables.append(
                        {
                            "id": uuid.uuid4().hex[:8],
                            "entree": {**entree, "repere": entree["repere"]},
                            "resultat": resultat,
                        }
                    )
                    st.session_state["cab_form_rev"] = form_rev + 1
                    ui.message_flash(
                        "success",
                        f"Départ « {entree['repere']} » ajouté : {ui.fr_num(resultat['section_mm2'], 1)} mm² "
                        f"protégé par {ui.fr_num(resultat['in_a'] or 0, 0)} A."
                        + (
                            f" — le tableau « {entree['tableau']} » n'existe pas encore dans le bilan de puissance."
                            if entree["tableau"] not in projet.get("tableaux", {})
                            else ""
                        ),
                    )
                    st.rerun()

    # --- Registre des départs -------------------------------------------------
    st.markdown('<div style="height:.35rem"></div>', unsafe_allow_html=True)
    with st.container(border=True):
        entete_gauche, entete_droite = st.columns([2.2, 1], vertical_alignment="center")
        with entete_gauche:
            ui.titre_carte(
                "Départs du carnet",
                f"{len(cables)} départ(s) enregistré(s) — sections, protections et chutes de tension.",
                "▤",
            )
        with entete_droite:
            if cables:
                nom_fichier = nom_fichier_sur(projet["infos"].get("nom", "projet"))
                st.download_button(
                    "Note de calcul (PDF)",
                    data=rapport_cables_pdf(projet),
                    file_name=f"Carnet_de_cables_{nom_fichier}.pdf",
                    mime="application/pdf",
                    icon="📄",
                    width="stretch",
                    key="cab_export_pdf",
                )

        if not cables:
            ui.carte_vide(
                "⚡",
                "Aucun départ dans le carnet",
                "Utilisez le formulaire ci-dessus pour dimensionner votre premier départ, puis ajoutez-le au carnet. "
                "Chaque départ ajouté alimente automatiquement la nomenclature et le devis.",
            )
        else:
            df = _tableau_departs(cables)
            st.dataframe(
                df,
                hide_index=True,
                width="stretch",
                height=min(80 + 35 * len(df), 480),
                column_config={
                    "Tableau": st.column_config.TextColumn("Tableau", width="small"),
                    "Repère": st.column_config.TextColumn("Repère", width="medium"),
                    "Tension": st.column_config.TextColumn("Tension", width="small"),
                    "P (kW)": st.column_config.NumberColumn("P (kW)", format="%.2f"),
                    "L (m)": st.column_config.NumberColumn("L (m)", format="%.1f"),
                    "Section (mm²)": st.column_config.NumberColumn("Section (mm²)", format="%.1f"),
                    "In (A)": st.column_config.NumberColumn("In (A)", format="%.0f"),
                    "Iz (A)": st.column_config.NumberColumn("Iz (A)", format="%.1f"),
                    "ΔU (%)": st.column_config.NumberColumn("ΔU (%)", format="%.2f"),
                    "ΔU max (%)": st.column_config.NumberColumn("ΔU max (%)", format="%.1f"),
                    "Statut": st.column_config.TextColumn("Statut", width="small"),
                    "Critère": st.column_config.TextColumn("Critère déterminant", width="medium"),
                },
            )

            nb_non_conformes = int((df["Statut"] != "Conforme").sum())
            if nb_non_conformes:
                st.warning(
                    f"{nb_non_conformes} départ(s) non conforme(s) : augmentez la section, réduisez la longueur "
                    "ou améliorez le mode de pose."
                )

            st.markdown('<div class="vp-sep"></div>', unsafe_allow_html=True)
            g1, g2, g3 = st.columns([2.2, 1.05, 1.05], vertical_alignment="bottom")
            libelles = [
                f"{i + 1:02d} · {c['entree'].get('tableau', '')} — {c['entree'].get('repere', '')} "
                f"({ui.fr_num(c['resultat'].get('section_mm2', 0), 1)} mm²)"
                for i, c in enumerate(cables)
            ]
            choix = g1.selectbox(
                "Sélectionner un départ", range(len(cables)), format_func=lambda i: libelles[i],
                key=f"w_cab_suppr_{len(cables)}", label_visibility="collapsed",
            )
            with g2.popover("Supprimer ce départ", width="stretch"):
                st.markdown(f"Confirmer la suppression de **{ui.esc(cables[choix]['entree'].get('repere', ''))}** ?")
                if st.button("Oui, supprimer", type="primary", key="cab_suppr_ok", width="stretch"):
                    cables.pop(choix)
                    ui.message_flash("info", "Départ supprimé du carnet.")
                    st.rerun()
            with g3.popover("Vider le carnet", width="stretch"):
                st.markdown(f"Supprimer les **{len(cables)} départ(s)** du carnet ? Cette action est irréversible.")
                if st.button("Oui, tout vider", type="primary", key="cab_vider_ok", width="stretch"):
                    cables.clear()
                    ui.message_flash("info", "Carnet de câbles vidé.")
                    st.rerun()

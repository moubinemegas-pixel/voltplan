"""Nomenclature et devis : lignes générées automatiquement, édition, lignes libres et exports."""

from __future__ import annotations

import hashlib
from typing import Any

import pandas as pd
import streamlit as st

from core import config, ui
from core.quote import (
    CATEGORIES_LIBRES,
    UNITES_LIBRES,
    ajouter_ligne_libre,
    construire_devis,
    designation_existe,
    enregistrer_modifications,
    reinitialiser_modifications,
    supprimer_ligne_libre,
)
from core.reporting import devis_pdf, excel_complet
from core.storage import nom_fichier_sur


def _signature(df: pd.DataFrame) -> str:
    texte = "|".join(df["Désignation"].astype(str)) + f"#{len(df)}"
    return hashlib.md5(texte.encode("utf-8")).hexdigest()[:8]


def _tableau_recap(totaux: dict[str, Any]) -> str:
    lignes = [
        ("Total brut HT", totaux["brut_ht"], False),
        (f"Remise ({ui.fr_num(totaux['remise_pct'], 1)} %)", -totaux["remise"] if totaux["remise"] else 0.0, False),
        ("Net HT", totaux["net_ht"], True),
        (f"TVA ({ui.fr_num(totaux['tva_pct'], 1)} %)", totaux["tva"], False),
        ("Total TTC", totaux["ttc"], True),
    ]
    html = "".join(
        f'<tr><td>{ui.esc(libelle)}</td><td style="font-weight:{"800" if fort else "600"}">'
        f'{ui.fr_num(montant, 2)} {ui.esc(config.DEVISE)}</td></tr>'
        for libelle, montant, fort in lignes
    )
    return f'<table class="vp-detail-table">{html}</table>'


def afficher() -> None:
    projet = st.session_state["projet"]
    infos = projet["infos"]
    reglages = projet["reglages"]
    devis = construire_devis(projet)
    totaux = devis["totaux"]

    ui.page_entete(
        "Nomenclature & devis",
        "Le devis se construit à partir du carnet de câbles et du bilan de puissance ; ajustez quantités et prix",
        "▦",
        ui.pastille(f"{len(devis['df'])} ligne(s)", "teal") if not devis["df"].empty else ui.pastille("Devis vide", "neutral"),
    )

    # La rangee d'indicateurs est reservee ici et remplie en fin de rendu, une fois
    # les eventuelles editions du tableau et les taux pris en compte.
    zone_kpi = st.container()
    st.markdown('<div style="height:.85rem"></div>', unsafe_allow_html=True)

    # --- Lignes du devis (pleine largeur pour editer confortablement) ---------
    with st.container(border=True):
        ui.titre_carte(
            "Lignes du devis",
            "Les colonnes Quantité et PU HT sont modifiables : vos ajustements sont conservés et "
            "réappliqués lorsque le projet évolue. Le montant HT se calcule automatiquement.",
            "▦",
        )
        df = devis["df"]
        if df.empty:
            ui.carte_vide(
                "▦", "Aucune ligne pour le moment",
                "Ajoutez des départs au carnet de câbles ou des circuits au bilan de puissance : la nomenclature "
                "(câbles, disjoncteurs) se génère toute seule. Vous pouvez aussi ajouter une ligne libre ci-dessous.",
            )
        else:
            affichage = df.copy()
            affichage["Montant HT"] = (
                pd.to_numeric(affichage["Quantité"], errors="coerce").fillna(0.0)
                * pd.to_numeric(affichage["PU HT"], errors="coerce").fillna(0.0)
            ).round(2)
            affichage["Catégorie"] = affichage["Catégorie"].astype(str).str.strip()

            rev = int(st.session_state.get("devis_rev", 0))
            cle_editeur = f"w_devis_editor_{rev}_{_signature(affichage)}"
            edite = st.data_editor(
                affichage,
                key=cle_editeur,
                num_rows="fixed",
                hide_index=True,
                width="stretch",
                height=min(86 + 35 * len(affichage), 560),
                disabled=["Catégorie", "Désignation", "Unité", "Montant HT"],
                column_config={
                    "Catégorie": st.column_config.TextColumn("Catégorie", width="small"),
                    "Désignation": st.column_config.TextColumn("Désignation", width="large"),
                    "Unité": st.column_config.TextColumn("Unité", width="small"),
                    "Quantité": st.column_config.NumberColumn(
                        "Quantité", min_value=0.0, step=1.0, format="%.2f", required=True,
                        help="Quantité en unité de la ligne (m, U, …).",
                    ),
                    "PU HT": st.column_config.NumberColumn(
                        "PU HT", min_value=0.0, step=1.0, format="%.2f", required=True,
                        help="Prix unitaire hors taxes dans la devise du projet.",
                    ),
                    "Montant HT": st.column_config.NumberColumn("Montant HT", format="%.2f"),
                },
            )
            enregistrer_modifications(projet, devis["base_df"], edite)
            devis = construire_devis(projet)
            totaux = devis["totaux"]

            deja_modifie = bool(projet.get("devis", {}).get("overrides"))
            g1, g2, _g3 = st.columns([1.35, 1.1, 2.4], vertical_alignment="center")
            if g1.button(
                "Réinitialiser les quantités et prix", icon=":material/restart_alt:", disabled=not deja_modifie,
                width="stretch", key="devis_reset",
                help="Efface vos ajustements manuels et restaure les quantités et prix calculés.",
            ):
                reinitialiser_modifications(projet)
                st.session_state["devis_rev"] = rev + 1
                ui.message_flash("info", "Quantités et prix calculés restaurés.")
                st.rerun()
            if deja_modifie:
                g2.markdown(ui.pastille("Modifications manuelles actives", "warn"), unsafe_allow_html=True)
            else:
                g2.markdown(ui.pastille("Valeurs calculées", "ok"), unsafe_allow_html=True)

    colonne_gauche, colonne_droite = st.columns([1.45, 1], gap="large")

    # --- Colonne principale : lignes libres -----------------------------------
    with colonne_gauche:
        with st.container(border=True):
            ui.titre_carte(
                "Lignes libres",
                "Ajoutez des postes non générés automatiquement : main d'œuvre, transport, études, fournitures…",
                "＋",
            )
            rev_libre = int(st.session_state.get("devis_libre_rev", 0))
            with st.form(f"form_ligne_libre_{rev_libre}", border=False):
                l1, l2 = st.columns([2.2, 1.4])
                designation = l1.text_input(
                    "Désignation", value="", placeholder="Ex. Main d'œuvre de pose et raccordement",
                    key=f"w_devis_libre_designation_{rev_libre}",
                )
                categorie = l2.selectbox(
                    "Catégorie", CATEGORIES_LIBRES, index=0, key=f"w_devis_libre_categorie_{rev_libre}"
                )
                l3, l4, l5, l6 = st.columns([0.8, 1.05, 1.05, 1.45])
                unite = l3.selectbox("Unité", UNITES_LIBRES, index=0, key=f"w_devis_libre_unite_{rev_libre}")
                quantite = l4.number_input(
                    "Quantité", min_value=0.0, max_value=1_000_000.0, value=1.0, step=1.0, format="%.2f",
                    key=f"w_devis_libre_quantite_{rev_libre}",
                )
                prix = l5.number_input(
                    "PU HT", min_value=0.0, max_value=10_000_000.0, value=0.0, step=10.0, format="%.2f",
                    key=f"w_devis_libre_prix_{rev_libre}",
                )
                l6.markdown('<div style="height:1.72rem"></div>', unsafe_allow_html=True)
                ajouter = l6.form_submit_button("Ajouter la ligne", type="primary", icon=":material/add:", width="stretch")

            if ajouter:
                designation_propre = " ".join((designation or "").split())
                if not designation_propre:
                    st.warning("Saisissez une désignation pour la ligne libre.")
                elif designation_existe(projet, designation_propre):
                    st.warning(f"La désignation « {designation_propre} » existe déjà dans le devis.")
                else:
                    ajouter_ligne_libre(projet, designation_propre, categorie, unite, float(quantite), float(prix))
                    st.session_state["devis_libre_rev"] = rev_libre + 1
                    ui.message_flash("success", f"Ligne libre « {designation_propre} » ajoutée au devis.")
                    st.rerun()

            lignes_libres = projet.get("devis", {}).get("lignes", [])
            if lignes_libres:
                st.markdown('<div class="vp-sep"></div>', unsafe_allow_html=True)
                s1, s2 = st.columns([2.4, 1], vertical_alignment="bottom")
                libelles = [l["designation"] for l in lignes_libres]
                choix = s1.selectbox(
                    "Ligne libre à supprimer", range(len(lignes_libres)),
                    format_func=lambda i: f"{lignes_libres[i].get('categorie', '')} · {libelles[i]}",
                    key=f"w_devis_suppr_{len(lignes_libres)}_{rev_libre}",
                )
                with s2.popover("Supprimer la ligne", width="stretch"):
                    st.markdown(f"Supprimer la ligne libre **{ui.esc(libelles[choix])}** ?")
                    if st.button("Oui, supprimer", type="primary", key="devis_suppr_ok", width="stretch"):
                        supprimer_ligne_libre(projet, libelles[choix])
                        st.session_state["devis_rev"] = int(st.session_state.get("devis_rev", 0)) + 1
                        ui.message_flash("info", "Ligne libre supprimée.")
                        st.rerun()

    # --- Colonne laterale : remise, TVA, recap et exports ---------------------
    with colonne_droite:
        with st.container(border=True):
            ui.titre_carte("Remise & TVA", "Les taux s'appliquent à l'ensemble du devis.", "◔")
            remise = st.slider(
                "Remise commerciale (%)", min_value=0.0, max_value=30.0,
                value=float(reglages.get("remise_pct", 0.0)), step=0.5, format="%.1f", key="w_devis_remise",
            )
            tva = st.slider(
                "TVA (%)", min_value=0.0, max_value=30.0,
                value=float(infos.get("tva", 20.0)), step=0.5, format="%.1f", key="w_devis_tva",
            )

        # Persistance des taux (avant tout nouveau calcul)
        taux_modifies = (
            abs(float(reglages.get("remise_pct", 0.0)) - float(remise)) > 1e-9
            or abs(float(infos.get("tva", 20.0)) - float(tva)) > 1e-9
        )
        taux_tva_modifie = abs(float(infos.get("tva", 20.0)) - float(tva)) > 1e-9
        reglages["remise_pct"] = float(remise)
        infos["tva"] = float(tva)
        if taux_tva_modifie:
            # Le formulaire d'informations du tableau de bord doit repartir de la
            # nouvelle TVA (et non de l'ancienne valeur encore retenue par ses widgets).
            st.session_state["infos_rev"] = int(st.session_state.get("infos_rev", 0)) + 1
        if taux_modifies:
            devis = construire_devis(projet)
            totaux = devis["totaux"]

        with zone_kpi:
            ui.kpi_grille(
                [
                    ("Total brut HT", ui.fr_num(totaux["brut_ht"], 0), config.DEVISE,
                     f"{len(devis['df'])} ligne(s) · {devis['nb_auto']} auto · {devis['nb_libres']} libre(s)", "▦", "ok"),
                    ("Remise", ui.fr_num(totaux["remise"], 0), config.DEVISE,
                     f"{ui.fr_num(totaux['remise_pct'], 1)} % du brut HT", "◔", "amber"),
                    ("Net HT", ui.fr_num(totaux["net_ht"], 0), config.DEVISE, "Après remise", "◑", "violet"),
                    ("Total TTC", ui.fr_num(totaux["ttc"], 0), config.DEVISE,
                     f"TVA {ui.fr_num(totaux['tva_pct'], 1)} % : {ui.fr_num(totaux['tva'], 0)} {config.DEVISE}", "▣", "bleu"),
                ]
            )

        with st.container(border=True):
            ui.titre_carte("Récapitulatif financier", "Montants exprimés en " + config.DEVISE + " hors taxes puis TTC.", "▣")
            st.markdown(_tableau_recap(totaux), unsafe_allow_html=True)

        with st.container(border=True):
            ui.titre_carte("Exports", "Diffusez le devis au format PDF ou retravaillez-le dans Excel.", "⬇")
            nom_fichier = nom_fichier_sur(infos.get("nom", "projet"))
            st.download_button(
                "Devis (PDF)",
                data=devis_pdf(projet, devis),
                file_name=f"Devis_{nom_fichier}.pdf",
                mime="application/pdf",
                type="primary",
                icon="📄",
                width="stretch",
                key="devis_export_pdf",
            )
            st.download_button(
                "Classeur complet (.xlsx)",
                data=excel_complet(projet, devis),
                file_name=f"Dossier_{nom_fichier}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                icon="📊",
                width="stretch",
                key="devis_export_xlsx",
            )
            if devis["df"].empty:
                st.markdown(
                    '<div class="vp-note" style="margin-top:.5rem">Le devis est vide : les exports ne contiendront '
                    "aucune ligne de chiffrage tant que le projet n'aura pas de départs, de circuits ou de lignes libres.</div>",
                    unsafe_allow_html=True,
                )

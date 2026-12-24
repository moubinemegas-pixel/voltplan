"""Tableau de bord : vue d'ensemble du projet, informations et exports."""

from __future__ import annotations

import datetime
from typing import Any

import streamlit as st

from core import config, ui
from core.cable import STATUT_CONFORME
from core.demo import exemple_projet
from core.load import bilan_global, repartition_par_type, resume_tableau
from core.quote import construire_devis
from core.reporting import excel_complet, rapport_complet_pdf
from core.storage import date_du_jour, nom_fichier_sur


def _charger_exemple() -> None:
    st.session_state["projet"] = exemple_projet()
    ui.reinitialiser_etat_widgets()
    ui.message_flash("success", "Projet d'exemple « Résidence Les Oliviers » chargé.")
    st.session_state["_nav_cible"] = config.NAV_DASHBOARD
    st.rerun()


def _date_objet(valeur: Any) -> datetime.date:
    try:
        return datetime.date.fromisoformat(str(valeur))
    except ValueError:
        return datetime.date.today()


def _etapes_html(etapes: list[tuple[bool, str, str]]) -> str:
    lignes = []
    for index, (fait, titre, texte) in enumerate(etapes, start=1):
        classe = "vp-etape vp-etape-fait" if fait else "vp-etape"
        marque = "✓" if fait else str(index)
        lignes.append(
            f'<div class="{classe}"><div class="vp-etape-num">{marque}</div>'
            f'<div class="vp-etape-corps"><div class="vp-etape-titre">{ui.esc(titre)}</div>'
            f'<div class="vp-etape-texte">{ui.esc(texte)}</div></div></div>'
        )
    return f'<div class="vp-etapes">{"".join(lignes)}</div>'


def afficher() -> None:
    projet = st.session_state["projet"]
    infos = projet["infos"]
    cables = projet.get("cables", [])
    tableaux = projet.get("tableaux", {})
    reglages = projet.get("reglages", {})
    ks = float(reglages.get("ks", 0.8))
    cos_phi = float(reglages.get("cos_phi", 0.85))
    tension = reglages.get("tension_generale", "400 V — Triphasé")

    bilan = bilan_global(tableaux, ks, cos_phi, tension)
    devis = construire_devis(projet)
    totaux = devis["totaux"]

    projet_vierge = not cables and not any(tableaux.values()) and devis["df"].empty

    droite = (
        ui.pastille(f"{len(cables)} départ(s) câblé(s)", "teal")
        if cables
        else ui.pastille("Projet vierge", "neutral")
    )
    ui.page_entete("Tableau de bord", "Vue d'ensemble du projet et accès rapide aux modules", "◈", droite)

    if projet_vierge:
        with st.container(border=True):
            ui.carte_vide(
                "⚡",
                "Bienvenue dans votre espace VoltPlan",
                "Démarrez un projet depuis zéro ou chargez un projet d'exemple pour découvrir le carnet "
                "de câbles, le bilan de puissance, le chiffrage et les exports PDF / Excel.",
            )
            zone_boutons = st.container()
            with zone_boutons:
                g1, g2 = st.columns([1.25, 1], vertical_alignment="center")
                if g1.button("Charger un projet d'exemple", type="primary", icon="✨", width="stretch", key="dash_exemple"):
                    _charger_exemple()
                if g2.button("Ouvrir le carnet de câbles", icon="⚡", width="stretch", key="dash_ouvrir_carnet"):
                    ui.aller_vers(config.NAV_CABLES)
            st.markdown(
                '<div class="vp-note" style="text-align:center;margin-top:.35rem">Vous pouvez aussi importer '
                "un fichier .json depuis la barre latérale, ou créer un tableau directement dans le bilan de puissance.</div>",
                unsafe_allow_html=True,
            )

    # --- Indicateurs clés -----------------------------------------------------
    nb_conformes = sum(1 for c in cables if c["resultat"].get("statut") == STATUT_CONFORME)
    calibre = bilan.get("calibre_principal_a")
    sous_puissance = f"Calibre de tête : {ui.fr_num(calibre, 0)} A" if calibre else "En attente des circuits"
    sous_cables = f"{nb_conformes}/{len(cables)} départ(s) conforme(s)" if cables else "Aucun départ câblé"

    ui.kpi_grille(
        [
            ("Départs câblés", ui.fr_num(len(cables)), "", sous_cables, "⚡", "ok"),
            (
                "Puissance appelée", ui.fr_num(bilan["p_appelee_w"] / 1000.0, 1), "kW",
                f"Ks = {ui.fr_num(ks, 2)} · cos φ = {ui.fr_num(cos_phi, 2)}", "◔", "amber",
            ),
            ("Puissance estimée", ui.fr_num(bilan["s_kva"], 1), "kVA", sous_puissance, "▤", "violet"),
            (
                "Budget matériel HT", ui.fr_num(totaux["net_ht"], 0), config.DEVISE,
                f"{len(devis['df'])} ligne(s) · TTC {ui.fr_num(totaux['ttc'], 0)} {config.DEVISE}", "▦", "bleu",
            ),
        ]
    )
    st.markdown('<div style="height:.35rem"></div>', unsafe_allow_html=True)

    # --- Colonne principale ---------------------------------------------------
    colonne_gauche, colonne_droite = st.columns([1.42, 1], gap="large")

    with colonne_gauche:
        with st.container(border=True):
            ui.titre_carte("Informations du projet", "Ces données figurent en tête des notes de calcul et du devis.", "📁")
            # Les cles sont versionnees pour que le formulaire reparte toujours des
            # valeurs du projet courant (exemple charge, JSON importe, projet recree).
            rev_infos = int(st.session_state.get("infos_rev", 0))
            with st.form(f"form_infos_projet_{rev_infos}", border=False):
                r1, r2 = st.columns([1.4, 1])
                nom_saisi = r1.text_input(
                    "Nom du projet", value=infos.get("nom", ""), key=f"w_info_{rev_infos}_nom"
                )
                client_saisi = r2.text_input(
                    "Client / Maître d'ouvrage", value=infos.get("client", ""), key=f"w_info_{rev_infos}_client"
                )
                r3, r4 = st.columns([1, 1])
                ref_saisie = r3.text_input(
                    "Référence / Affaire", value=infos.get("reference", ""), key=f"w_info_{rev_infos}_ref"
                )
                auteur_saisi = r4.text_input(
                    "Auteur / Bureau d'études", value=infos.get("auteur", ""), key=f"w_info_{rev_infos}_auteur"
                )
                r5, r6 = st.columns([1, 1])
                date_saisie = r5.date_input(
                    "Date du projet", value=_date_objet(infos.get("date")), format="DD/MM/YYYY",
                    key=f"w_info_{rev_infos}_date",
                )
                tva_saisie = r6.number_input(
                    "TVA (%)", min_value=0.0, max_value=30.0,
                    value=float(infos.get("tva", 20.0)), step=0.5, key=f"w_info_{rev_infos}_tva",
                )
                enregistrer = st.form_submit_button("Enregistrer les informations", type="primary", icon="💾")

            if enregistrer:
                projet["infos"].update(
                    {
                        "nom": (nom_saisi or "").strip() or "Projet sans nom",
                        "client": (client_saisi or "").strip(),
                        "reference": (ref_saisie or "").strip(),
                        "auteur": (auteur_saisi or "").strip(),
                        "date": date_saisie.isoformat() if date_saisie else date_du_jour(),
                        "tva": float(tva_saisie),
                    }
                )
                # Le curseur de TVA de la page devis doit repartir de la nouvelle valeur,
                # et le formulaire afficher les valeurs normalisees qui viennent d'etre enregistrees.
                st.session_state.pop("w_devis_tva", None)
                st.session_state["infos_rev"] = rev_infos + 1
                ui.message_flash("success", "Informations du projet enregistrées.")
                st.rerun()

        with st.container(border=True):
            ui.titre_carte("Avancement de l'étude", "Suivez les étapes clés et accédez directement au module concerné.", "◈")
            etapes = [
                (
                    bool(infos.get("client") or infos.get("reference") or infos.get("auteur")),
                    "Cadrer le projet",
                    "Renseignez le client, la référence et l'auteur du dossier." if not infos.get("client")
                    else f"Client : {infos.get('client')}",
                ),
                (
                    bool(cables),
                    "Dimensionner les départs",
                    f"{len(cables)} départ(s) au carnet de câbles." if cables
                    else "Calculez sections, protections et chutes de tension.",
                ),
                (
                    any(tableaux.values()),
                    "Construire le bilan de puissance",
                    f"{len(tableaux)} tableau(x) · {sum(resume_tableau(c)['nb_circuits'] for c in tableaux.values())} circuit(s)."
                    if any(tableaux.values()) else "Créez vos tableaux et ajoutez les circuits avec leur coefficient Ku.",
                ),
                (
                    not devis["df"].empty,
                    "Chiffrer et exporter",
                    f"{len(devis['df'])} ligne(s) · {ui.fr_montant(totaux['ttc'], 0)} TTC." if not devis["df"].empty
                    else "Le devis se construit automatiquement à partir des modules précédents.",
                ),
            ]
            st.markdown(_etapes_html(etapes), unsafe_allow_html=True)
            st.markdown('<div style="height:.55rem"></div>', unsafe_allow_html=True)
            b1, b2, b3 = st.columns(3)
            if b1.button("⚡ Carnet de câbles", key="dash_go_cables", width="stretch"):
                ui.aller_vers(config.NAV_CABLES)
            if b2.button("▤ Bilan de puissance", key="dash_go_bilan", width="stretch"):
                ui.aller_vers(config.NAV_BILAN)
            if b3.button("▦ Nomenclature & devis", key="dash_go_devis", width="stretch"):
                ui.aller_vers(config.NAV_DEVIS)

    with colonne_droite:
        with st.container(border=True):
            ui.titre_carte("Répartition par tableau", "Puissance absorbée (après Ku) et part de chaque tableau.", "▤")
            if bilan["tableaux"] and bilan["p_absorbe_w"] > 0:
                items = [
                    (
                        ligne["tableau"],
                        ligne["part_pct"],
                        f"{ui.fr_num(ligne['p_absorbe_w'] / 1000.0, 1)} kW",
                    )
                    for ligne in bilan["tableaux"]
                ]
                ui.barres(items)
            else:
                st.markdown('<div class="vp-muted">Ajoutez des circuits dans le bilan de puissance pour visualiser la répartition.</div>', unsafe_allow_html=True)

            st.markdown('<div class="vp-sous-titre-section">Par usage</div>', unsafe_allow_html=True)
            repartition = repartition_par_type(tableaux)
            if repartition:
                ui.barres(
                    [
                        (r["type"], r["part_pct"], f"{ui.fr_num(r['p_absorbe_w'] / 1000.0, 1)} kW")
                        for r in repartition
                    ],
                    couleur="linear-gradient(90deg, #d97706, #fbbf24)",
                )
            else:
                st.markdown('<div class="vp-muted">Aucune donnée par usage pour le moment.</div>', unsafe_allow_html=True)

        with st.container(border=True):
            ui.titre_carte("Livrables du projet", "Générez le dossier complet ou le classeur de travail.", "⬇")
            if projet_vierge:
                st.markdown('<div class="vp-muted">Les exports seront disponibles dès que le projet contiendra des données.</div>', unsafe_allow_html=True)
            else:
                nom_fichier = nom_fichier_sur(infos.get("nom", "projet"))
                pdf = rapport_complet_pdf(projet, devis)
                xlsx = excel_complet(projet, devis)
                st.download_button(
                    "Dossier technique complet (PDF)",
                    data=pdf,
                    file_name=f"Dossier_{nom_fichier}.pdf",
                    mime="application/pdf",
                    type="primary",
                    icon="📄",
                    width="stretch",
                )
                st.download_button(
                    "Classeur Excel complet (.xlsx)",
                    data=xlsx,
                    file_name=f"Dossier_{nom_fichier}.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    icon="📊",
                    width="stretch",
                )
                st.markdown(
                    '<div class="vp-note" style="margin-top:.45rem">Le dossier PDF rassemble la page de garde, '
                    "la note de calcul du carnet de câbles, le bilan de puissance et le devis. Le classeur Excel "
                    "contient les trois feuilles correspondantes.</div>",
                    unsafe_allow_html=True,
                )

"""Bilan de puissance : tableaux, circuits, coefficients de foisonnement et synthèse."""

from __future__ import annotations

from typing import Any

import pandas as pd
import streamlit as st

from core import config, ui
from core.cable import TENSIONS
from core.load import (
    KU_DEFAUT,
    TYPES_CIRCUITS,
    bilan_global,
    courant_estime,
    nouveau_circuit,
    puissance_absorbee,
    puissance_installee,
    repartition_par_type,
    resume_tableau,
)
from core.reporting import rapport_bilan_pdf
from core.storage import nom_fichier_sur

ONGLET_SYNTHESE = "Synthèse globale"
ONGLET_NOUVEAU = "＋ Nouveau tableau"


def _maj_ku(cle_type: str, cle_ku: str) -> None:
    """Callback : aligne le coefficient Ku sur l'usage sélectionné."""
    type_choisi = st.session_state.get(cle_type, "Divers")
    st.session_state[cle_ku] = float(KU_DEFAUT.get(type_choisi, 0.8))


def _tableau_circuits(circuits: list[dict[str, Any]]) -> pd.DataFrame:
    lignes = []
    for c in circuits:
        lignes.append(
            {
                "Circuit": c["nom"],
                "Usage": c["type"],
                "Qté": int(c["quantite"]),
                "P unitaire (W)": float(c["puissance_w"]),
                "P installée (W)": puissance_installee(c),
                "Ku": float(c["ku"]),
                "P absorbée (W)": puissance_absorbee(c),
            }
        )
    return pd.DataFrame(lignes)


def _onglet_tableau(nom_tableau: str, ti: int, projet: dict[str, Any], tableaux: dict[str, list[dict[str, Any]]]) -> None:
    """Contenu d'un onglet de tableau : indicateurs, ajout de circuits et liste."""
    circuits = tableaux[nom_tableau]
    reglages = projet["reglages"]
    tension_g = reglages.get("tension_generale", "400 V — Triphasé")
    cos_g = float(reglages.get("cos_phi", 0.85))

    resume = resume_tableau(circuits)
    i_estime = courant_estime(resume["p_absorbe_w"], tension_g, cos_g)

    ui.kpi_grille(
        [
            ("Puissance installée", ui.fr_num(resume["p_installee_w"] / 1000.0, 1), "kW",
             "Avant application des Ku", "◔", "ok"),
            ("Puissance absorbée", ui.fr_num(resume["p_absorbe_w"] / 1000.0, 1), "kW",
             "Après coefficients Ku", "◑", "amber"),
            ("Courant estimé", ui.fr_num(i_estime, 1), "A",
             f"{tension_g.split(' — ')[0]} · cos φ = {ui.fr_num(cos_g, 2)}", "⚡", "violet"),
            ("Départs", ui.fr_num(resume["nb_departs"]), "", f"{resume['nb_circuits']} circuit(s)", "▤", "bleu"),
        ]
    )

    st.markdown('<div style="height:.35rem"></div>', unsafe_allow_html=True)

    gauche, droite = st.columns([1, 1.45], gap="large")

    with gauche:
        with st.container(border=True):
            ui.titre_carte("Ajouter un circuit", "Le coefficient Ku est proposé selon l'usage et reste ajustable.", "＋")
            rev = int(st.session_state.get("bilan_form_rev", 0))
            cle_nom = f"w_bil_{ti}_{rev}_nom"
            cle_type = f"w_bil_{ti}_{rev}_type"
            cle_ku = f"w_bil_{ti}_{rev}_ku"

            nom_saisi = st.text_input(
                "Nom du circuit", value="", placeholder="Ex. Éclairage séjour", key=cle_nom
            )
            type_defaut = "Divers"
            type_choisi = st.selectbox(
                "Usage", TYPES_CIRCUITS, index=TYPES_CIRCUITS.index(type_defaut),
                key=cle_type, on_change=_maj_ku, args=(cle_type, cle_ku),
            )
            q1, q2 = st.columns(2)
            quantite = q1.number_input("Quantité", min_value=1, max_value=500, value=1, step=1, key=f"w_bil_{ti}_{rev}_qte")
            puissance = q2.number_input(
                "Puissance unitaire (W)", min_value=0.0, max_value=500000.0, value=1000.0, step=100.0,
                format="%.0f", key=f"w_bil_{ti}_{rev}_pu",
            )
            ku = st.slider(
                "Coefficient d'utilisation Ku", min_value=0.05, max_value=1.0,
                value=float(KU_DEFAUT[type_defaut]), step=0.05, format="%.2f",
                key=cle_ku, help="Part de la puissance installée réellement appelée en fonctionnement normal.",
            )

            if st.button("Ajouter le circuit", type="primary", icon=":material/add:", width="stretch", key=f"bil_ajouter_{ti}"):
                if not (nom_saisi or "").strip():
                    st.warning("Donnez un nom au circuit avant de l'ajouter.")
                else:
                    circuits.append(nouveau_circuit(nom_saisi, type_choisi, int(quantite), float(puissance), float(ku)))
                    st.session_state["bilan_form_rev"] = rev + 1
                    ui.message_flash("success", f"Circuit « {nom_saisi.strip()} » ajouté au tableau {nom_tableau}.")
                    st.rerun()

    with droite:
        with st.container(border=True):
            ui.titre_carte(
                "Circuits du tableau",
                f"{resume['nb_circuits']} circuit(s) · {resume['nb_departs']} départ(s) · "
                f"{ui.fr_num(resume['p_installee_w'] / 1000.0, 1)} kW installés.",
                "▤",
            )
            if not circuits:
                ui.carte_vide(
                    "▤", "Tableau sans circuit",
                    "Ajoutez vos circuits (éclairage, prises, chauffage, IRVE…) pour calculer la puissance "
                    "absorbée du tableau et alimenter le bilan général.",
                )
            else:
                df = _tableau_circuits(circuits)
                st.dataframe(
                    df, hide_index=True, width="stretch", height=min(80 + 35 * len(df), 420),
                    column_config={
                        "Circuit": st.column_config.TextColumn("Circuit", width="medium"),
                        "Usage": st.column_config.TextColumn("Usage", width="small"),
                        "Qté": st.column_config.NumberColumn("Qté", format="%d"),
                        "P unitaire (W)": st.column_config.NumberColumn("P unitaire (W)", format="%.0f"),
                        "P installée (W)": st.column_config.NumberColumn("P installée (W)", format="%.0f"),
                        "Ku": st.column_config.NumberColumn("Ku", format="%.2f"),
                        "P absorbée (W)": st.column_config.NumberColumn("P absorbée (W)", format="%.0f"),
                    },
                )
                st.markdown('<div class="vp-sep"></div>', unsafe_allow_html=True)
                g1, g2, g3 = st.columns([2.2, 0.95, 0.85], vertical_alignment="bottom")
                libelles = [
                    f"{i + 1:02d} · {c['nom']} — {c['type']} ({ui.fr_num(c['quantite'], 0)} × {ui.fr_num(c['puissance_w'], 0)} W, Ku {ui.fr_num(c['ku'], 2)})"
                    for i, c in enumerate(circuits)
                ]
                choix = g1.selectbox(
                    "Sélectionner un circuit", range(len(circuits)), format_func=lambda i: libelles[i],
                    key=f"w_bil_{ti}_suppr_{len(circuits)}", label_visibility="collapsed",
                )
                with g2.popover("Supprimer", width="stretch"):
                    st.markdown(f"Supprimer le circuit **{ui.esc(circuits[choix]['nom'])}** du tableau {ui.esc(nom_tableau)} ?")
                    if st.button("Oui, supprimer", type="primary", key=f"bil_suppr_ok_{ti}", width="stretch"):
                        nom_supprime = circuits.pop(choix)["nom"]
                        ui.message_flash("info", f"Circuit « {nom_supprime} » supprimé.")
                        st.rerun()
                with g3.popover("Vider", width="stretch"):
                    st.markdown(f"Supprimer les **{len(circuits)} circuit(s)** du tableau {ui.esc(nom_tableau)} ?")
                    if st.button("Oui, tout vider", type="primary", key=f"bil_vider_ok_{ti}", width="stretch"):
                        circuits.clear()
                        ui.message_flash("info", f"Tableau {nom_tableau} vidé.")
                        st.rerun()

    st.markdown('<div class="vp-sep"></div>', unsafe_allow_html=True)
    with st.expander("Supprimer ce tableau", expanded=False):
        st.markdown(
            f"La suppression du tableau **{ui.esc(nom_tableau)}** retire définitivement ses "
            f"**{len(circuits)} circuit(s)** du bilan de puissance."
        )
        if st.button("Supprimer le tableau", icon=":material/delete:", key=f"bil_suppr_tab_{ti}"):
            tableaux.pop(nom_tableau, None)
            st.session_state["bilan_onglet"] = ONGLET_SYNTHESE
            st.session_state["bilan_tabs_rev"] = int(st.session_state.get("bilan_tabs_rev", 0)) + 1
            ui.message_flash("info", f"Tableau « {nom_tableau} » supprimé.")
            st.rerun()


def _onglet_synthese(projet: dict[str, Any], tableaux: dict[str, list[dict[str, Any]]]) -> None:
    """Contenu de l'onglet de synthèse globale."""
    reglages = projet["reglages"]

    with st.container(border=True):
        ui.titre_carte(
            "Paramètres de foisonnement",
            "Le coefficient Ks s'applique à la somme des puissances absorbées des tableaux ; "
            "le cos φ et la tension générale servent au calcul du courant de pointe.",
            "◔",
        )
        s1, s2, s3 = st.columns([1.1, 1.1, 1.2])
        ks = s1.slider(
            "Coefficient de simultanéité global Ks", min_value=0.30, max_value=1.0,
            value=float(reglages.get("ks", 0.8)), step=0.05, format="%.2f", key="w_bil_ks",
            help="Part de la puissance absorbée réellement appelée en pointe sur l'installation.",
        )
        cos_phi = s2.slider(
            "Facteur de puissance global cos φ", min_value=0.60, max_value=1.0,
            value=float(reglages.get("cos_phi", 0.85)), step=0.01, format="%.2f", key="w_bil_cos",
        )
        tensions = list(TENSIONS.keys())
        tension = s3.selectbox(
            "Tension générale de l'installation", tensions,
            index=tensions.index(reglages.get("tension_generale", tensions[1])),
            key="w_bil_tension",
        )

    reglages["ks"] = float(ks)
    reglages["cos_phi"] = float(cos_phi)
    reglages["tension_generale"] = tension

    bilan = bilan_global(tableaux, ks, cos_phi, tension)

    st.markdown('<div style="height:.85rem"></div>', unsafe_allow_html=True)

    if not tableaux:
        with st.container(border=True):
            ui.carte_vide(
                "▤", "Aucun tableau dans le bilan",
                "Créez un premier tableau (TGBT, TD RDC, TD Étage…) depuis l'onglet « ＋ Nouveau tableau », "
                "puis ajoutez ses circuits pour obtenir la puissance appelée et le calibre de tête.",
            )
        return

    calibre = bilan.get("calibre_principal_a")
    calibre_txt = ui.fr_num(calibre, 0) if calibre else "> 1000"
    formule_i = (
        f"{tension.split(' — ')[0]} · I = P / (√3 · U · cos φ)" if "Triphasé" in tension
        else f"{tension.split(' — ')[0]} · I = P / (U · cos φ)"
    )
    ui.kpi_grille(
        [
            ("Puissance appelée", ui.fr_num(bilan["p_appelee_w"] / 1000.0, 1), "kW",
             f"P absorbée {ui.fr_num(bilan['p_absorbe_w'] / 1000.0, 1)} kW × Ks {ui.fr_num(ks, 2)}", "◔", "ok"),
            ("Puissance apparente", ui.fr_num(bilan["s_kva"], 1), "kVA",
             f"cos φ = {ui.fr_num(cos_phi, 2)}", "◑", "amber"),
            ("Courant de pointe", ui.fr_num(bilan["i_pointe_a"], 1), "A", formule_i, "⚡", "violet"),
            ("Calibre de tête", calibre_txt, "A",
             f"Protection générale — P installée {ui.fr_num(bilan['p_installee_w'] / 1000.0, 1)} kW", "▣", "bleu"),
        ]
    )

    st.markdown('<div style="height:.35rem"></div>', unsafe_allow_html=True)

    gauche, droite = st.columns([1.3, 1], gap="large")

    with gauche:
        with st.container(border=True):
            ui.titre_carte("Synthèse par tableau", "Puissances installée, absorbée, part et courant estimé.", "▤")
            lignes = [
                [
                    ligne["tableau"],
                    ui.fr_num(ligne["nb_circuits"]),
                    ui.fr_num(ligne["nb_departs"]),
                    ui.fr_num(ligne["p_installee_w"] / 1000.0, 2),
                    ui.fr_num(ligne["p_absorbe_w"] / 1000.0, 2),
                    f"{ui.fr_num(ligne['part_pct'], 1)} %",
                    ui.fr_num(ligne["courant_estime_a"], 1),
                ]
                for ligne in bilan["tableaux"]
            ]
            total = [
                "TOTAL",
                ui.fr_num(sum(l["nb_circuits"] for l in bilan["tableaux"])),
                ui.fr_num(sum(l["nb_departs"] for l in bilan["tableaux"])),
                ui.fr_num(bilan["p_installee_w"] / 1000.0, 2),
                ui.fr_num(bilan["p_absorbe_w"] / 1000.0, 2),
                "100,0 %",
                ui.fr_num(courant_estime(bilan["p_absorbe_w"], tension, cos_phi), 1),
            ]
            st.markdown(
                ui.tableau_html(
                    ["Tableau", "Circ.", "Départs", "P inst. (kW)", "P abs. (kW)", "Part", "I est. (A)"],
                    lignes + [total],
                    colonnes_num={1, 2, 3, 4, 5, 6},
                    classe="vp-table-compact",
                    ligne_totale=True,
                ),
                unsafe_allow_html=True,
            )
            st.markdown(
                '<div class="vp-note" style="margin-top:.5rem">I estimé par tableau = P absorbée / '
                "(√3 × U × cos φ) en triphasé, ou P absorbée / (U × cos φ) en monophasé. "
                "Le courant de pointe global, lui, est calculé sur la puissance appelée (après Ks).</div>",
                unsafe_allow_html=True,
            )

    with droite:
        with st.container(border=True):
            ui.titre_carte("Répartition par tableau", "Part de chaque tableau dans la puissance absorbée.", "◑")
            if bilan["p_absorbe_w"] > 0:
                ui.barres(
                    [
                        (ligne["tableau"], ligne["part_pct"], f"{ui.fr_num(ligne['p_absorbe_w'] / 1000.0, 1)} kW")
                        for ligne in bilan["tableaux"]
                    ]
                )
            else:
                st.markdown('<div class="vp-muted">Renseignez des puissances pour afficher la répartition.</div>', unsafe_allow_html=True)

            st.markdown('<div class="vp-sous-titre-section">Par usage</div>', unsafe_allow_html=True)
            repartition = repartition_par_type(tableaux)
            if repartition:
                ui.barres(
                    [(r["type"], r["part_pct"], f"{ui.fr_num(r['p_absorbe_w'] / 1000.0, 1)} kW") for r in repartition],
                    couleur="linear-gradient(90deg, #d97706, #fbbf24)",
                )
            else:
                st.markdown('<div class="vp-muted">Aucune puissance absorbée à répartir.</div>', unsafe_allow_html=True)

    st.markdown('<div style="height:.35rem"></div>', unsafe_allow_html=True)
    with st.container(border=True):
        g1, g2 = st.columns([2.4, 1], vertical_alignment="center")
        with g1:
            st.markdown(
                '<div class="vp-encart"><b>Lecture du bilan.</b> La puissance appelée vaut '
                f"<b>{ui.fr_num(bilan['p_appelee_w'] / 1000.0, 1)} kW</b> pour une puissance installée de "
                f"{ui.fr_num(bilan['p_installee_w'] / 1000.0, 1)} kW. Le courant de pointe de "
                f"<b>{ui.fr_num(bilan['i_pointe_a'], 1)} A</b> conduit à un calibre de tête de "
                f"<b>{calibre_txt} A</b>. Vérifiez la compatibilité avec le raccordement souscrit auprès du distributeur.</div>",
                unsafe_allow_html=True,
            )
        with g2:
            nom_fichier = nom_fichier_sur(projet["infos"].get("nom", "projet"))
            st.download_button(
                "Bilan de puissance (PDF)",
                data=rapport_bilan_pdf(projet),
                file_name=f"Bilan_de_puissance_{nom_fichier}.pdf",
                mime="application/pdf",
                icon="📄",
                width="stretch",
                key="bil_export_pdf",
            )


def afficher() -> None:
    projet = st.session_state["projet"]
    tableaux: dict[str, list[dict[str, Any]]] = projet.setdefault("tableaux", {})
    nb_circuits = sum(len(c) for c in tableaux.values())

    ui.page_entete(
        "Bilan de puissance",
        "Tableaux, circuits et foisonnement : de la puissance installée au calibre de la protection de tête",
        "▤",
        ui.pastille(f"{len(tableaux)} tableau(x) · {nb_circuits} circuit(s)", "teal") if tableaux else ui.pastille("Aucun tableau", "neutral"),
    )

    onglet_actif = st.session_state.get("bilan_onglet", ONGLET_SYNTHESE)
    if onglet_actif not in [ONGLET_SYNTHESE, *tableaux.keys(), ONGLET_NOUVEAU]:
        onglet_actif = ONGLET_SYNTHESE
    rev = int(st.session_state.get("bilan_tabs_rev", 0))

    libelles = [ONGLET_SYNTHESE, *tableaux.keys(), ONGLET_NOUVEAU]
    onglets = st.tabs(libelles, key=f"bilan_tabs_{rev}", default=onglet_actif)
    st.session_state["bilan_onglet"] = onglet_actif

    # Onglet 1 : synthese globale
    with onglets[0]:
        _onglet_synthese(projet, tableaux)

    # Onglets des tableaux
    for ti, nom_tableau in enumerate(tableaux.keys(), start=1):
        with onglets[ti]:
            _onglet_tableau(nom_tableau, ti, projet, tableaux)

    # Dernier onglet : creation d'un tableau
    with onglets[-1]:
        with st.container(border=True):
            ui.titre_carte(
                "Créer un tableau",
                "Un tableau regroupe des circuits alimentés depuis un même point (TGBT, tableau divisionnaire, "
                "tableau terminal…). Son nom doit être unique.",
                "＋",
            )
            rev_form = int(st.session_state.get("bilan_new_rev", 0))
            with st.form(f"form_nouveau_tableau_{rev_form}", border=False):
                c1, c2 = st.columns([2, 1], vertical_alignment="bottom")
                nom_saisi = c1.text_input(
                    "Nom du nouveau tableau", value="", placeholder="Ex. TD Étage, TGBT, Tableau piscine…",
                    key=f"w_bil_new_nom_{rev_form}",
                )
                valider = c2.form_submit_button("Créer le tableau", type="primary", icon=":material/add:", width="stretch")

            if valider:
                nom_propre = " ".join((nom_saisi or "").split())[:40]
                if not nom_propre:
                    st.warning("Saisissez un nom de tableau.")
                elif nom_propre in tableaux:
                    st.warning(f"Un tableau nommé « {nom_propre} » existe déjà.")
                elif nom_propre in (ONGLET_SYNTHESE, ONGLET_NOUVEAU):
                    st.warning("Ce nom est réservé, choisissez-en un autre.")
                else:
                    tableaux[nom_propre] = []
                    st.session_state["bilan_onglet"] = nom_propre
                    st.session_state["bilan_tabs_rev"] = rev + 1
                    st.session_state["bilan_new_rev"] = rev_form + 1
                    ui.message_flash("success", f"Tableau « {nom_propre} » créé. Ajoutez-lui ses circuits.")
                    st.rerun()

            if tableaux:
                st.markdown(
                    '<div class="vp-note" style="margin-top:.6rem">Tableaux existants : '
                    + ", ".join(ui.esc(nom) for nom in tableaux.keys())
                    + ".</div>",
                    unsafe_allow_html=True,
                )
            else:
                st.markdown(
                    '<div class="vp-note" style="margin-top:.6rem">Astuce : commencez par le tableau général '
                    "basse tension (TGBT), puis créez vos tableaux divisionnaires.</div>",
                    unsafe_allow_html=True,
                )

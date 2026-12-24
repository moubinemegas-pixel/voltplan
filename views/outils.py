"""Outils complémentaires : compensation réactive, bornes IRVE, conversions d'unités."""

from __future__ import annotations

import uuid
from typing import Any

import pandas as pd
import streamlit as st

from core import ui
from core.cable import (
    MATERIAUX,
    POSES,
    SECTIONS_MM2,
    STATUT_CONFORME,
    TENSIONS,
    section_suivante,
)
from core.tools import (
    AWG_VERS_MM2,
    BTU_H_VERS_W,
    CV_VERS_KW,
    IRVE_PRESETS,
    compensation_reactive,
    etude_irve,
    puissance_vers_courant,
)

TENSIONS_LISTE = list(TENSIONS.keys())


def _onglet_condensateurs() -> None:
    gauche, droite = st.columns([1, 1], gap="large")
    with gauche:
        with st.container(border=True):
            ui.titre_carte(
                "Batterie de condensateurs",
                "Calcule la puissance réactive à installer pour relever le facteur de puissance "
                "d'une installation et réduire le courant appelé.",
                "◔",
            )
            p_kw = st.number_input(
                "Puissance active de l'installation (kW)", min_value=1.0, max_value=100_000.0,
                value=100.0, step=5.0, format="%.1f", key="w_cond_p",
            )
            cos_initial = st.slider(
                "cos φ initial (avant compensation)", min_value=0.50, max_value=0.99,
                value=0.75, step=0.01, format="%.2f", key="w_cond_ci",
            )
            cos_cible = st.slider(
                "cos φ visé (après compensation)", min_value=0.80, max_value=1.00,
                value=0.95, step=0.01, format="%.2f", key="w_cond_cc",
            )
            tension = st.selectbox("Tension de l'installation", TENSIONS_LISTE, index=1, key="w_cond_tension")
            st.markdown(
                '<div class="vp-note" style="margin-top:.35rem">Qc = P × (tan φ<sub>initial</sub> − tan φ<sub>visé</sub>). '
                "Le module normalisé immédiatement supérieur est proposé.</div>",
                unsafe_allow_html=True,
            )

    with droite:
        with st.container(border=True):
            ui.titre_carte("Résultat", "Puissance réactive et module de condensateurs à prévoir.", "◎")
            try:
                res = compensation_reactive(float(p_kw), float(cos_initial), float(cos_cible), tension)
            except ValueError as exc:
                st.warning(str(exc))
                return

            i_avant = res["i_avant_a"]
            i_apres = res["i_apres_a"]
            st.markdown(
                f'<div class="vp-res-groupe">'
                f'<div class="vp-res vp-res-principal"><span>Puissance réactive à installer</span>'
                f'<b>{ui.fr_num(res["qc_kvar"], 1)} kvar</b><small>Qc calculée</small></div>'
                f'<div class="vp-res"><span>Module proposé</span><b>{ui.fr_num(res["module_kvar"], 1)} kvar</b>'
                f'<small>Module standard supérieur</small></div>'
                f'<div class="vp-res"><span>Courant appelé</span><b>{ui.fr_num(i_apres, 0)} A</b>'
                f'<small>avant : {ui.fr_num(i_avant, 0)} A → −{ui.fr_num(res["reduction_pct"], 1)} %</small></div>'
                f'</div>'
                f'<div class="vp-sous-titre-section">Détail</div>'
                f'<table class="vp-detail-table">'
                f'<tr><td>tan φ initial</td><td>{ui.fr_num(res["tan_initial"], 3)}</td></tr>'
                f'<tr><td>tan φ visé</td><td>{ui.fr_num(res["tan_cible"], 3)}</td></tr>'
                f'<tr><td>Puissance apparente avant</td><td>{ui.fr_num(res["s_avant_kva"], 1)} kVA</td></tr>'
                f'<tr><td>Puissance apparente après</td><td>{ui.fr_num(res["s_apres_kva"], 1)} kVA</td></tr>'
                f'<tr><td>Courant avant / après</td><td>{ui.fr_num(i_avant, 1)} A → {ui.fr_num(i_apres, 1)} A</td></tr>'
                f'</table>',
                unsafe_allow_html=True,
            )
            st.markdown(
                '<div class="vp-encart" style="margin-top:.85rem"><b>Bon à savoir.</b> Une batterie de condensateurs '
                "se choisit aussi selon la distorsion harmonique (présence de variateurs, d'alimentations à découpage) : "
                "prévoir dans ce cas des condensateurs protégés ou un filtrage adapté. Vérifiez la résonance avec le "
                "transformateur et la répartition des gradins de puissance.</div>",
                unsafe_allow_html=True,
            )


def _onglet_irve() -> None:
    projet = st.session_state["projet"]
    cable_ajoute = False
    gauche, droite = st.columns([1, 1.08], gap="large")

    with gauche:
        with st.container(border=True):
            ui.titre_carte(
                "Étude d'une borne de recharge",
                "Ligne dédiée conforme à la NF C 15-100-7-722 : section minimale de 10 mm² en cuivre, "
                "chute de tension limitée et protection adaptée.",
                "⚡",
            )
            presets = list(IRVE_PRESETS.keys())
            preset = st.selectbox("Puissance de la borne", presets, index=1, key="w_irve_preset")
            f1, f2 = st.columns(2)
            longueur = f1.number_input(
                "Longueur de la ligne (m)", min_value=1.0, max_value=500.0, value=15.0, step=1.0,
                format="%.1f", key="w_irve_longueur",
            )
            materiau = f2.selectbox("Conducteur", MATERIAUX, index=0, key="w_irve_materiau")
            g1, g2 = st.columns(2)
            pose = g1.selectbox(
                "Mode de pose", list(POSES.keys()), index=2, format_func=lambda c: POSES[c]["label"], key="w_irve_pose"
            )
            temperature = g2.selectbox(
                "Température ambiante (°C)", [25, 30, 35, 40, 45, 50], index=1,
                format_func=lambda t: f"{t} °C", key="w_irve_temperature",
            )
            circuits_groupes = st.number_input(
                "Nombre de circuits groupés avec la borne", min_value=1, max_value=20, value=1, step=1,
                key="w_irve_groupement",
            )

    with droite:
        with st.container(border=True):
            ui.titre_carte("Résultat de l'étude", "Section retenue, protection et chute de tension.", "◎")
            etude = etude_irve(preset, float(longueur), pose, float(temperature), int(circuits_groupes), materiau)
            e, r = etude["entree"], etude["resultat"]
            conforme = r["statut"] == STATUT_CONFORME
            classe = "" if conforme else " vp-res-danger"
            statut = ui.pastille("Conforme", "ok") if conforme else ui.pastille("Non conforme", "err")
            section_txt = f"{ui.fr_num(r['section_mm2'], 1) if r['section_mm2'] not in SECTIONS_MM2 else ui.fr_num(r['section_mm2'], 0)} mm²"
            in_txt = f"{ui.fr_num(r['in_a'], 0)} A" if r.get("in_a") else "—"

            st.markdown(
                f'<div class="vp-res-groupe">'
                f'<div class="vp-res vp-res-principal{classe}"><span>Section de la ligne dédiée</span>'
                f'<b>{section_txt}</b><small>{ui.esc(materiau)} · U-1000 R2V (PR) · {ui.esc(preset)}</small></div>'
                f'<div class="vp-res"><span>Protection</span><b>{in_txt}</b><small>Ib = {ui.fr_num(r["ib_a"], 1)} A</small></div>'
                f'<div class="vp-res"><span>Chute de tension</span><b>{ui.fr_num(r["du_pct"], 2)} %</b>'
                f'<small>max {ui.fr_num(r["du_max_pct"], 1)} % · {ui.fr_num(r["du_volts"], 1)} V</small></div>'
                f'<div class="vp-res"><span>Iz corrigée</span><b>{ui.fr_num(r["iz_corrigee_a"], 1)} A</b>'
                f'<small>k total = {ui.fr_num(r["k_total"], 2)}</small></div>'
                f'<div class="vp-res"><span>Statut</span><div style="margin-top:.35rem">{statut}</div>'
                f'<small>{ui.esc(r["critere"]) if conforme else "Voir alertes"}</small></div>'
                f'</div>'
                f'<table class="vp-detail-table" style="margin-top:.6rem">'
                f'<tr><td>Courant d\'emploi (cos φ = 1)</td><td>{ui.fr_num(r["ib_a"], 1)} A</td></tr>'
                f'<tr><td>Section minimale IRVE</td><td>{ui.fr_num(r["s_min_mm2"], 0)} mm²</td></tr>'
                f'<tr><td>Longueur maximale (critère ΔU)</td><td>{ui.fr_num(r["longueur_max_m"], 0)} m</td></tr>'
                f'</table>',
                unsafe_allow_html=True,
            )
            for message in r.get("messages", []):
                st.error(message)

            repere = f"IRVE {preset.split(' — ')[0]}"
            if st.button(
                "Ajouter cette ligne au carnet de câbles", type="primary", icon=":material/add:", width="stretch", key="irve_ajouter"
            ):
                projet.setdefault("cables", []).append(
                    {
                        "id": uuid.uuid4().hex[:8],
                        "entree": {"tableau": "TGBT", "repere": repere, **e},
                        "resultat": r,
                    }
                )
                cable_ajoute = True

    if cable_ajoute:
        ui.message_flash("success", f"Ligne « {repere} » ajoutée au carnet de câbles ({section_txt}).")
        st.rerun()

    with st.container(border=True):
        ui.titre_carte("Rappels normatifs — NF C 15-100-7-722", "Points de vérification lors de la conception d'une ligne IRVE.", "◎")
        rappels = [
            ("Ligne dédiée", "Chaque borne de recharge est alimentée par un circuit spécialisé dédié, repéré et identifié."),
            ("Section minimale", "10 mm² en cuivre (ou section équivalente en aluminium) pour la ligne de la borne, "
             "sauf étude spécifique justifiant une section inférieure."),
            ("Protection différentielle", "Dispositif différentiel 30 mA dédié : type A, ou type B si la borne n'intègre pas "
             "de détection des courants continus résiduels (≥ 6 mA)."),
            ("Protection contre les surintensités", "Disjoncteur adapté au courant nominal de la borne (16 A ou 32 A), "
             "courbe C ou adaptée au profil de charge."),
            ("Vérifications complémentaires", "Schéma de liaison à la terre (TT, TN-S…), prise de terre, report de l'arrêt "
             "d'urgence et état des lieux de l'installation avant raccordement."),
        ]
        st.markdown(
            "".join(
                f'<div style="display:flex;gap:.6rem;padding:.42rem 0;border-bottom:1px solid #eef2f6">'
                f'<span style="color:#0f766e;font-weight:800">✓</span>'
                f'<div style="font-size:.86rem;color:#334155;line-height:1.5"><b style="color:#0f172a">{ui.esc(titre)}</b> — {ui.esc(texte)}</div></div>'
                for titre, texte in rappels
            ),
            unsafe_allow_html=True,
        )
        st.markdown(
            '<div class="vp-note" style="margin-top:.55rem">Synthèse pédagogique : reportez-vous toujours au texte '
            "officiel de la norme et aux prescriptions du fabricant de la borne.</div>",
            unsafe_allow_html=True,
        )


def _onglet_convertisseur() -> None:
    c1, c2, c3 = st.columns([1.2, 1, 1], gap="large")

    with c1:
        with st.container(border=True):
            ui.titre_carte("Puissance → courant", "Convertit une puissance active en courant d'emploi.", "⚡")
            p_kw = st.number_input(
                "Puissance active (kW)", min_value=0.0, max_value=100_000.0, value=10.0, step=1.0,
                format="%.1f", key="w_conv_p",
            )
            tension = st.selectbox("Tension", TENSIONS_LISTE, index=1, key="w_conv_tension")
            cos_phi = st.slider("cos φ", min_value=0.50, max_value=1.00, value=0.85, step=0.01, format="%.2f", key="w_conv_cos")
            res = puissance_vers_courant(float(p_kw), tension, float(cos_phi))
            st.markdown(
                f'<table class="vp-detail-table">'
                f'<tr><td>Courant d\'emploi I</td><td>{ui.fr_num(res["courant_a"], 1)} A</td></tr>'
                f'<tr><td>Puissance apparente S</td><td>{ui.fr_num(res["s_kva"], 2)} kVA</td></tr>'
                f'<tr><td>Puissance réactive Q</td><td>{ui.fr_num(res["q_kvar"], 2)} kvar</td></tr>'
                f'</table>'
                f'<div class="vp-note" style="margin-top:.4rem">Monophasé : I = P / (U × cos φ) — triphasé : '
                f"I = P / (√3 × U × cos φ).</div>",
                unsafe_allow_html=True,
            )

    with c2:
        with st.container(border=True):
            ui.titre_carte("CV → kW", "Puissance mécanique vers puissance électrique équivalente.", "◈")
            cv = st.number_input(
                "Puissance (CV)", min_value=0.0, max_value=10_000.0, value=5.0, step=0.5, format="%.2f", key="w_conv_cv"
            )
            st.markdown(
                f'<div class="vp-res vp-res-principal" style="grid-column:auto"><span>Puissance équivalente</span>'
                f'<b>{ui.fr_num(float(cv) * CV_VERS_KW, 2)} kW</b><small>1 CV = {ui.fr_num(CV_VERS_KW, 4)} kW</small></div>',
                unsafe_allow_html=True,
            )

        with st.container(border=True):
            ui.titre_carte("AWG → mm²", "Sections américaines vers sections métriques.", "⇄")
            awg = st.selectbox("Calibre AWG / kcmil", list(AWG_VERS_MM2.keys()), index=8, key="w_conv_awg")
            mm2 = AWG_VERS_MM2[awg]
            normalisee = section_suivante(mm2)
            st.markdown(
                f'<div class="vp-res"><span>Section géométrique</span><b>{ui.fr_num(mm2, 2)} mm²</b>'
                f'<small>Section normalisée supérieure : {ui.fr_num(normalisee or 0, 1)} mm²</small></div>',
                unsafe_allow_html=True,
            )

    with c3:
        with st.container(border=True):
            ui.titre_carte("BTU/h → W", "Puissance frigorifique ou thermique.", "❄")
            btu = st.number_input(
                "Puissance (BTU/h)", min_value=0.0, max_value=1_000_000.0, value=12000.0, step=500.0,
                format="%.0f", key="w_conv_btu",
            )
            st.markdown(
                f'<div class="vp-res vp-res-principal" style="grid-column:auto"><span>Puissance équivalente</span>'
                f'<b>{ui.fr_num(float(btu) * BTU_H_VERS_W, 0)} W</b><small>1 BTU/h = {ui.fr_num(BTU_H_VERS_W, 4)} W</small></div>',
                unsafe_allow_html=True,
            )
        with st.container(border=True):
            ui.titre_carte("kcal/h → W", "Puissance frigorifique usuelle en froid domestique.", "❄")
            kcal = st.number_input(
                "Puissance (kcal/h)", min_value=0.0, max_value=1_000_000.0, value=3000.0, step=100.0,
                format="%.0f", key="w_conv_kcal",
            )
            st.markdown(
                f'<div class="vp-res"><span>Puissance équivalente</span><b>{ui.fr_num(float(kcal) * 1.163, 0)} W</b>'
                f'<small>1 kcal/h = 1,163 W</small></div>',
                unsafe_allow_html=True,
            )

    with st.container(border=True):
        ui.titre_carte("Table de correspondance AWG / kcmil", "Valeurs de section géométrique (sans isolation).", "▤")
        df = pd.DataFrame(
            {
                "Calibre": list(AWG_VERS_MM2.keys()),
                "Section (mm²)": [round(v, 2) for v in AWG_VERS_MM2.values()],
                "Section normalisée (mm²)": [section_suivante(v) for v in AWG_VERS_MM2.values()],
            }
        )
        st.dataframe(df, hide_index=True, width="stretch", height=300)


def afficher() -> None:
    ui.page_entete(
        "Outils",
        "Compensation réactive, ligne de recharge de véhicule électrique et conversions d'unités",
        "⚙",
        ui.pastille("3 calculateurs", "teal"),
    )
    onglets = st.tabs(["Condensateurs", "Bornes IRVE", "Convertisseur"], key="outils_tabs")
    with onglets[0]:
        _onglet_condensateurs()
    with onglets[1]:
        _onglet_irve()
    with onglets[2]:
        _onglet_convertisseur()

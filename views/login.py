"""Ecran de connexion VoltPlan."""

from __future__ import annotations

from typing import Mapping

import streamlit as st

from core import config, ui
from core.auth import authentifier


def _hero_html() -> str:
    points = [
        ("⚡", "Carnet de câbles NF C 15-100 : courant admissible, chute de tension, court-circuit"),
        ("▤", "Bilan de puissance multi-tableaux avec coefficients Ku et foisonnement Ks"),
        ("▦", "Nomenclature et devis estimatif éditables, exportables en Excel"),
        ("◈", "Notes de calcul et dossier technique PDF prêts à diffuser"),
    ]
    points_html = "".join(
        f'<div class="vp-hero-point"><span class="vp-hero-point-icone">{icone}</span><span>{texte}</span></div>'
        for icone, texte in points
    )
    return (
        '<div class="vp-hero">'
        f'<div style="display:flex;align-items:center;gap:.65rem;margin-bottom:1.25rem">'
        f'{ui.logo_svg(44)}<div><div style="font-size:1.3rem;font-weight:800;letter-spacing:-.025em;color:#0f172a;line-height:1">'
        'Volt<span style="color:#0f766e">Plan</span></div>'
        '<div style="font-size:.66rem;color:#64748b;letter-spacing:.1em;text-transform:uppercase;font-weight:700;margin-top:.2rem">'
        'Ingénierie électrique</div></div></div>'
        '<span class="vp-hero-badge"><i></i>Dimensionnement · NF C 15-100</span>'
        '<h1>Vos études électriques, <em>claires</em> et traçables.</h1>'
        '<p class="vp-hero-texte">VoltPlan réunit le carnet de câbles, le bilan de puissance, le chiffrage '
        'et les notes de calcul dans un espace de travail unique — du premier départ à la note de calcul.</p>'
        f'<div class="vp-hero-points">{points_html}</div>'
        '<div class="vp-hero-stats">'
        '<div class="vp-hero-stat"><b>4</b><span>modules métier intégrés</span></div>'
        '<div class="vp-hero-stat"><b>PDF + Excel</b><span>livrables prêts à diffuser</span></div>'
        '<div class="vp-hero-stat"><b>100 %</b><span>projet sauvegardable en JSON</span></div>'
        '</div></div>'
    )


def afficher(utilisateurs: Mapping[str, str], demo: bool) -> None:
    """Affiche la page de connexion (sans barre laterale)."""
    st.markdown(
        "<style>section[data-testid='stSidebar'], [data-testid='stSidebarCollapsedControl'], "
        "[data-testid='stExpandSidebarButton'] "
        "{display:none !important;} .block-container {padding-top: 2.4rem !important;}</style>",
        unsafe_allow_html=True,
    )

    colonne_gauche, colonne_droite = st.columns([1.18, 1], gap="large", vertical_alignment="top")

    with colonne_gauche:
        st.markdown(_hero_html(), unsafe_allow_html=True)

    with colonne_droite:
        with st.container(border=True):
            st.markdown(
                f'<div style="display:flex;align-items:center;gap:.6rem">{ui.logo_svg(40)}'
                '<div><div style="font-weight:800;font-size:1.05rem;color:#0f172a;line-height:1.1">'
                'Volt<span style="color:#0f766e">Plan</span></div>'
                '<div style="font-size:.66rem;color:#64748b;letter-spacing:.09em;text-transform:uppercase;font-weight:700">'
                'Espace de travail</div></div></div>',
                unsafe_allow_html=True,
            )
            st.markdown(
                '<div class="vp-connexion-titre">Connexion</div>'
                '<div class="vp-connexion-sous">Accédez à votre espace de dimensionnement électrique.</div>',
                unsafe_allow_html=True,
            )
            with st.form("form_connexion", border=False):
                utilisateur = st.text_input("Identifiant", key="w_login_user", placeholder="Votre identifiant")
                mot_de_passe = st.text_input(
                    "Mot de passe", type="password", key="w_login_pw", placeholder="Votre mot de passe"
                )
                soumis = st.form_submit_button("Se connecter", type="primary", width="stretch", icon="🔓")

            if soumis:
                if authentifier(utilisateur, mot_de_passe, utilisateurs):
                    st.session_state["authenticated"] = True
                    st.session_state["utilisateur"] = utilisateur.strip()
                    st.session_state.pop("_login_erreur", None)
                    st.session_state["_flash"] = ("success", f"Bienvenue {utilisateur.strip()} !")
                    st.rerun()
                else:
                    st.session_state["_login_erreur"] = (
                        "Identifiants incorrects. Vérifiez votre identifiant et votre mot de passe."
                    )

            erreur = st.session_state.pop("_login_erreur", None)
            if erreur:
                st.error(erreur)

            if demo:
                st.markdown(
                    '<div class="vp-encart" style="margin-top:.85rem">'
                    "<b>Mode démonstration</b><br>Identifiant : <b>" + ui.esc(config.DEMO_USER) + "</b> · "
                    "Mot de passe : <b>" + ui.esc(config.DEMO_PASSWORD) + "</b><br>"
                    "Définissez vos propres utilisateurs dans <code>.streamlit/secrets.toml</code> "
                    "pour désactiver ce compte et sécuriser l'accès.</div>",
                    unsafe_allow_html=True,
                )

    st.markdown(
        '<div class="vp-pied" style="margin-top:2.4rem">'
        f'<div><b>{ui.esc(config.APP_NAME)}</b> {ui.esc(config.APP_VERSION)} — {ui.esc(config.APP_TAGLINE)}</div>'
        "<div>Outil d'aide à la conception : les résultats doivent être validés par un professionnel qualifié.</div>"
        "</div>",
        unsafe_allow_html=True,
    )

"""VoltPlan — dimensionnement électrique & chiffrage (application Streamlit).

Point d'entrée : configuration de la page, authentification, barre latérale
(navigation, projet actif, sauvegarde / import JSON) et routage vers les vues.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import streamlit as st

from core import config, ui
from core.auth import charger_utilisateurs
from core.storage import deserialiser_projet, nom_fichier_sur, nouveau_projet, serialiser_projet
from views import bilan, cables, dashboard, devis, guide, login, outils

RACINE = Path(__file__).resolve().parent

st.set_page_config(
    page_title=f"{config.APP_NAME} — {config.APP_TAGLINE}",
    page_icon=str(RACINE / "assets" / "mark.png"),
    layout="wide",
    initial_sidebar_state="expanded",
)

VUES = {
    config.NAV_DASHBOARD: dashboard.afficher,
    config.NAV_CABLES: cables.afficher,
    config.NAV_BILAN: bilan.afficher,
    config.NAV_DEVIS: devis.afficher,
    config.NAV_OUTILS: outils.afficher,
    config.NAV_GUIDE: guide.afficher,
}

COMPTEURS = (
    "devis_rev",
    "devis_libre_rev",
    "bilan_tabs_rev",
    "bilan_new_rev",
    "bilan_form_rev",
    "cab_form_rev",
    "infos_rev",
)


# ---------------------------------------------------------------------------
# Session et utilisateurs
# ---------------------------------------------------------------------------


def _initialiser_session() -> None:
    """Initialise les clés de session manquantes (sans écraser l'existant)."""
    ss = st.session_state
    if "projet" not in ss:
        ss["projet"] = nouveau_projet()
    ss.setdefault("authenticated", False)
    ss.setdefault("utilisateur", "")
    ss.setdefault("nav", config.NAV_DASHBOARD)
    ss.setdefault("bilan_onglet", "Synthèse globale")
    for compteur in COMPTEURS:
        ss.setdefault(compteur, 0)


def _charger_utilisateurs() -> tuple[dict[str, str], bool]:
    """Lit les utilisateurs autorisés depuis les secrets, l'environnement ou la démo."""
    secrets_auth: Any = None
    try:
        if "auth" in st.secrets:
            secrets_auth = st.secrets["auth"]
    except Exception:
        secrets_auth = None
    return charger_utilisateurs(secrets_auth, os.environ.get("VOLTPLAN_USERS"))


# ---------------------------------------------------------------------------
# Barre latérale
# ---------------------------------------------------------------------------


def _carte_projet_html(projet: dict[str, Any]) -> str:
    infos = projet.get("infos", {})
    nb_cables = len(projet.get("cables", []))
    nb_circuits = sum(len(c) for c in projet.get("tableaux", {}).values())
    nb_tableaux = len(projet.get("tableaux", {}))
    return (
        '<div class="vp-side-carte">'
        '<div class="vp-side-label">Projet actif</div>'
        f'<div class="vp-side-projet">{ui.esc(infos.get("nom") or "Projet sans nom")}</div>'
        '<div class="vp-side-meta">'
        f'<div><b>{nb_cables}</b><span>départ(s)</span></div>'
        f'<div><b>{nb_circuits}</b><span>circuit(s)</span></div>'
        f'<div><b>{nb_tableaux}</b><span>tableau(x)</span></div>'
        "</div></div>"
    )


def _barre_laterale(utilisateurs: dict[str, str], demo: bool) -> None:
    projet: dict[str, Any] = st.session_state["projet"]

    with st.sidebar:
        st.markdown(ui.marque_html(42, "Ingénierie électrique"), unsafe_allow_html=True)
        st.markdown(_carte_projet_html(projet), unsafe_allow_html=True)

        st.markdown('<div class="vp-side-titre">Navigation</div>', unsafe_allow_html=True)
        # Cible de navigation demandée par une vue (bouton, chargement d'exemple…).
        cible = st.session_state.pop("_nav_cible", None)
        if cible in config.NAV_OPTIONS:
            st.session_state["nav"] = cible
        st.radio(
            "Navigation",
            config.NAV_OPTIONS,
            format_func=lambda page: f"{config.NAV_ICONS.get(page, '•')}   {page}",
            key="nav",
            label_visibility="collapsed",
        )

        st.markdown('<div class="vp-side-titre">Projet</div>', unsafe_allow_html=True)
        nom_fichier = nom_fichier_sur(projet["infos"].get("nom", "projet"))
        st.download_button(
            "Sauvegarder le projet (.json)",
            data=serialiser_projet(projet).encode("utf-8"),
            file_name=f"VoltPlan_{nom_fichier}.json",
            mime="application/json",
            icon="💾",
            width="stretch",
            key="side_sauvegarde",
            help="Télécharge le projet complet (informations, câbles, tableaux, réglages, devis) pour le reprendre plus tard.",
        )
        st.file_uploader(
            "Importer un projet JSON",
            type=["json"],
            key="side_import",
            label_visibility="collapsed",
        )
        importe = st.session_state.get("side_import")
        if importe is not None:
            identifiant = getattr(importe, "file_id", None) or f"{importe.name}:{importe.size}"
            if st.session_state.get("_import_traite") != identifiant:
                try:
                    charge = deserialiser_projet(importe.getvalue())
                except ValueError as exc:
                    st.error(f"Import impossible : {exc}")
                else:
                    st.session_state["projet"] = charge
                    st.session_state["_import_traite"] = identifiant
                    ui.reinitialiser_etat_widgets()
                    ui.message_flash("success", f"Projet « {charge['infos']['nom']} » importé.")
                    st.session_state["_nav_cible"] = config.NAV_DASHBOARD
                    st.rerun()

        with st.popover("Nouveau projet", icon="📄", width="stretch"):
            courant = st.session_state["projet"]
            deja_vierge = (
                not courant.get("cables")
                and not any(courant.get("tableaux", {}).values())
                and not courant.get("devis", {}).get("lignes")
                and not courant.get("devis", {}).get("overrides")
                and courant.get("infos", {}).get("nom", "") in ("", "Nouveau projet")
                and not courant.get("infos", {}).get("client", "")
            )
            if deja_vierge:
                st.markdown("Le projet en cours est déjà vierge : il n'y a rien à effacer.")
            else:
                st.markdown(
                    "Créer un projet vierge ? Le projet en cours sera remplacé — pensez à le sauvegarder "
                    "au préalable si nécessaire."
                )
                if st.button("Confirmer la création", type="primary", icon=":material/check:", key="side_nouveau_ok", width="stretch"):
                    st.session_state["projet"] = nouveau_projet()
                    ui.reinitialiser_etat_widgets()
                    ui.message_flash("info", "Nouveau projet vierge créé.")
                    st.session_state["_nav_cible"] = config.NAV_DASHBOARD
                    st.rerun()

        st.markdown('<div class="vp-side-titre">Session</div>', unsafe_allow_html=True)
        role = "Compte de démonstration" if demo else "Compte configuré"
        st.markdown(
            '<div class="vp-side-carte" style="margin-bottom:.5rem">'
            f'<div class="vp-side-label">{ui.esc(role)}</div>'
            f'<div class="vp-side-projet" style="font-size:.88rem">{ui.esc(st.session_state.get("utilisateur", ""))}</div>'
            "</div>",
            unsafe_allow_html=True,
        )
        if st.button("Se déconnecter", icon=":material/logout:", key="side_deconnexion", width="stretch"):
            st.session_state.clear()
            st.rerun()

        st.markdown(
            f'<div class="vp-note" style="color:#7f97a5;margin-top:.7rem;font-size:.7rem;line-height:1.5">'
            f"{ui.esc(config.APP_NAME)} {ui.esc(config.APP_VERSION)}<br>{ui.esc(config.APP_TAGLINE)}</div>",
            unsafe_allow_html=True,
        )


# ---------------------------------------------------------------------------
# Point d'entrée
# ---------------------------------------------------------------------------


def main() -> None:
    ui.injecter_css()
    _initialiser_session()
    utilisateurs, demo = _charger_utilisateurs()

    if not st.session_state.get("authenticated", False):
        login.afficher(utilisateurs, demo)
        return

    _barre_laterale(utilisateurs, demo)
    ui.afficher_flash()

    page = st.session_state.get("nav", config.NAV_DASHBOARD)
    if page not in VUES:
        page = config.NAV_DASHBOARD
    VUES[page]()
    ui.render_pied()


main()

"""Composants d'interface et feuille de style de VoltPlan."""

from __future__ import annotations

import html
import itertools
from typing import Any, Iterable

import streamlit as st

from . import config

_COMPTEUR_SVG = itertools.count(1)


# ---------------------------------------------------------------------------
# Formatage
# ---------------------------------------------------------------------------


def esc(valeur: Any) -> str:
    """Echappe une chaine pour une insertion HTML."""
    return html.escape("" if valeur is None else str(valeur), quote=True)


def fr_num(valeur: float, decimales: int = 0) -> str:
    """Nombre au format francais : espace fine insecable pour les milliers, virgule decimale."""
    try:
        valeur = float(valeur)
    except (TypeError, ValueError):
        return "-"
    texte = f"{valeur:,.{decimales}f}".replace(",", "\u202f").replace(".", ",")
    return texte.replace("-", "−") if texte.startswith("-") else texte


def fr_montant(valeur: float, decimales: int = 0, devise: str | None = None) -> str:
    """Montant formate avec la devise."""
    return f"{fr_num(valeur, decimales)} {devise or config.DEVISE}"


def fr_pct(valeur: float, decimales: int = 1) -> str:
    return f"{fr_num(valeur, decimales)} %"


# ---------------------------------------------------------------------------
# Logo / marque
# ---------------------------------------------------------------------------


def logo_svg(taille: int = 44) -> str:
    """Marque VoltPlan (carre degrade, eclair blanc, etincelle ambre)."""
    identifiant = f"vp-g{next(_COMPTEUR_SVG)}"
    return f"""<svg width="{taille}" height="{taille}" viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
<defs><linearGradient id="{identifiant}" x1="6" y1="4" x2="58" y2="62" gradientUnits="userSpaceOnUse">
<stop stop-color="#115e59"/><stop offset="1" stop-color="#14b8a6"/></linearGradient></defs>
<rect width="64" height="64" rx="16" fill="url(#{identifiant})"/>
<path d="M37.7 7.2 16.2 36.6h13.3L24.7 57l23.1-31.4H34.2L37.7 7.2Z" fill="#ffffff"/>
<circle cx="49.2" cy="13.6" r="3.8" fill="#fbbf24"/>
</svg>"""


def marque_html(taille: int = 40, sous_titre: str | None = None) -> str:
    """Bloc marque (logo + nom) pour la barre laterale sombre."""
    sous = f'<div class="vp-marque-sous">{esc(sous_titre)}</div>' if sous_titre else ""
    return (
        f'<div class="vp-marque">{logo_svg(taille)}'
        f'<div><div class="vp-marque-nom">Volt<span>Plan</span></div>{sous}</div></div>'
    )


# ---------------------------------------------------------------------------
# Composants HTML
# ---------------------------------------------------------------------------


def _kpi_html(label: str, valeur: str, unite: str = "", sous: str = "", icone: str = "",
              ton: str = "ok") -> str:
    """Construit le HTML d'une carte d'indicateur cle."""
    icone_html = f'<span class="vp-kpi-icone">{esc(icone)}</span>' if icone else ""
    unite_html = f'<span class="vp-kpi-unite">{esc(unite)}</span>' if unite else ""
    sous_html = f'<div class="vp-kpi-sous">{sous}</div>' if sous else ""
    return (
        f'<div class="vp-kpi vp-kpi-{esc(ton)}">'
        f'<div class="vp-kpi-tete">{icone_html}<span>{esc(label)}</span></div>'
        f'<div class="vp-kpi-valeur">{esc(valeur)}{unite_html}</div>{sous_html}</div>'
    )


def kpi(label: str, valeur: str, unite: str = "", sous: str = "", icone: str = "",
        ton: str = "ok") -> None:
    """Carte d'indicateur cle (a placer dans une colonne)."""
    st.markdown(_kpi_html(label, valeur, unite, sous, icone, ton), unsafe_allow_html=True)


def kpi_grille(items: Iterable[Any]) -> None:
    """Rangee d'indicateurs cles qui s'adapte a la largeur disponible.

    Chaque element est un tuple (label, valeur, unite, sous, icone, ton) ou un
    dictionnaire avec les memes cles ; le nombre de colonnes s'ajuste tout seul
    (4 en grand ecran, 2 sur un ecran etroit).
    """
    cartes = []
    for item in items:
        if isinstance(item, dict):
            cartes.append(_kpi_html(**item))
        else:
            cartes.append(_kpi_html(*item))
    st.markdown(f'<div class="vp-kpi-grille">{"".join(cartes)}</div>', unsafe_allow_html=True)


def pastille(texte: str, ton: str = "neutral") -> str:
    """Retourne le HTML d'une pastille de statut."""
    return f'<span class="vp-pill vp-pill-{esc(ton)}">{esc(texte)}</span>'


def page_entete(titre: str, sous_titre: str = "", icone: str = "◈", droite: str = "") -> None:
    """En-tete de page : icone degradee, titre, sous-titre et zone de droite optionnelle."""
    droite_html = f'<div class="vp-entete-droite">{droite}</div>' if droite else ""
    st.markdown(
        f'<div class="vp-entete"><div class="vp-entete-gauche">'
        f'<div class="vp-entete-icone">{esc(icone)}</div>'
        f'<div><h1>{esc(titre)}</h1><p>{esc(sous_titre)}</p></div></div>{droite_html}</div>',
        unsafe_allow_html=True,
    )


def titre_carte(titre: str, sous_titre: str = "", icone: str = "") -> None:
    """Titre compact a placer en haut d'une carte (conteneur avec bordure)."""
    icone_html = f'<span class="vp-carte-icone">{esc(icone)}</span>' if icone else ""
    sous_html = f'<div class="vp-carte-sous">{esc(sous_titre)}</div>' if sous_titre else ""
    st.markdown(
        f'<div class="vp-carte-entete">{icone_html}<div>'
        f'<div class="vp-carte-titre">{esc(titre)}</div>{sous_html}</div></div>',
        unsafe_allow_html=True,
    )


def carte_vide(icone: str, titre: str, texte: str) -> None:
    """Etat vide illustre."""
    st.markdown(
        f'<div class="vp-vide"><div class="vp-vide-icone">{esc(icone)}</div>'
        f'<h3>{esc(titre)}</h3><p>{esc(texte)}</p></div>',
        unsafe_allow_html=True,
    )


def barres(items: Iterable[tuple[str, float, str]], couleur: str | None = None) -> None:
    """Petit graphique a barres horizontales en HTML/CSS.

    items : (libelle, pourcentage 0-100, valeur formatee affichee a droite).
    """
    items = list(items)
    if not items:
        st.markdown('<div class="vp-muted">Aucune donnée à afficher.</div>', unsafe_allow_html=True)
        return
    lignes = []
    for libelle, pct, valeur in items:
        largeur = max(0.0, min(100.0, float(pct)))
        style = f' style="width:{largeur:.1f}%;background:{couleur}"' if couleur else f' style="width:{largeur:.1f}%"'
        lignes.append(
            f'<div class="vp-barre-ligne"><div class="vp-barre-label" title="{esc(libelle)}">{esc(libelle)}</div>'
            f'<div class="vp-barre-piste"><div class="vp-barre-remplissage"{style}></div></div>'
            f'<div class="vp-barre-valeur">{esc(valeur)}</div></div>'
        )
    st.markdown(f'<div class="vp-barres">{"".join(lignes)}</div>', unsafe_allow_html=True)


def message_flash(type_message: str, texte: str) -> None:
    """Programme un message affiche au prochain rendu (apres rerun)."""
    st.session_state["_flash"] = (type_message, texte)


def afficher_flash() -> None:
    """Affiche et consomme le message en attente."""
    flash = st.session_state.pop("_flash", None)
    if not flash:
        return
    type_message, texte = flash
    icones = {"success": "✅", "info": "ℹ️", "warning": "⚠️", "error": "⛔"}
    try:
        st.toast(texte, icon=icones.get(type_message, "ℹ️"))
    except Exception:
        pass


def aller_vers(page: str) -> None:
    """Demande un changement de page et relance l'application.

    La radio de navigation etant deja instanciee quand une vue appelle cette
    fonction, la cible est transmise par une cle temporaire appliquee au debut
    du rendu suivant (avant l'instanciation de la radio).
    """
    st.session_state["_nav_cible"] = page
    st.rerun()


def reinitialiser_etat_widgets() -> None:
    """Oublie les valeurs saisies dans les formulaires (apres chargement d'un projet)."""
    for cle in list(st.session_state.keys()):
        if isinstance(cle, str) and cle.startswith("w_"):
            del st.session_state[cle]
    for compteur in (
        "devis_rev", "devis_libre_rev", "bilan_tabs_rev", "bilan_new_rev", "bilan_form_rev", "cab_form_rev", "infos_rev",
    ):
        st.session_state[compteur] = int(st.session_state.get(compteur, 0)) + 1
    st.session_state["bilan_onglet"] = "Synthèse globale"


def tableau_html(
    entetes: Iterable[str],
    lignes: Iterable[Iterable[Any]],
    colonnes_num: Iterable[int] = (),
    classe: str = "",
    ligne_totale: bool = False,
) -> str:
    """Tableau HTML simple (lecture seule), aligne sur le style des tables du guide.

    entetes : libelles des colonnes ; lignes : iterable de lignes de cellules
    (deja formatees en texte) ; colonnes_num : index des colonnes numeriques
    (alignees a droite) ; ligne_totale : met en evidence la derniere ligne.
    """
    nums = set(colonnes_num)
    tete = "".join(
        f'<th class="{"num" if i in nums else ""}">{esc(h)}</th>' for i, h in enumerate(entetes)
    )
    lignes = list(lignes)
    corps = ""
    for index, ligne in enumerate(lignes):
        attr = ' class="vp-total"' if ligne_totale and index == len(lignes) - 1 else ""
        corps += f"<tr{attr}>" + "".join(
            f'<td class="{"num" if i in nums else ""}">{esc(cellule)}</td>' for i, cellule in enumerate(ligne)
        ) + "</tr>"
    classes = f"vp-table {classe}".strip()
    return (
        f'<div class="vp-table-wrap"><table class="{classes}"><thead><tr>{tete}</tr></thead>'
        f"<tbody>{corps}</tbody></table></div>"
    )


def render_pied() -> None:
    """Pied de page global (zone principale)."""
    st.markdown(
        '<div class="vp-pied">'
        f'<div><b>{esc(config.APP_NAME)}</b> {esc(config.APP_VERSION)} — {esc(config.APP_TAGLINE)}</div>'
        '<div>Outil d\'aide à la conception : les résultats doivent être validés par un professionnel qualifié.</div>'
        '</div>',
        unsafe_allow_html=True,
    )


# ---------------------------------------------------------------------------
# Feuille de style
# ---------------------------------------------------------------------------


_CSS = """
<style>
:root {
  --vp-teal: #0f766e; --vp-teal-600: #0d9488; --vp-teal-700: #115e59;
  --vp-teal-50: #f0fdfa; --vp-teal-100: #ccfbf1; --vp-amber: #d97706;
  --vp-ink: #0f172a; --vp-slate: #334155; --vp-muted: #64748b;
  --vp-line: #e5eaf0; --vp-bg: #f4f6f8; --vp-card: #ffffff;
}

/* ---------- Base ---------- */
.stApp {
  background:
    radial-gradient(1100px 480px at 88% -12%, rgba(13,148,136,.13), transparent 62%),
    radial-gradient(900px 420px at -8% 0%, rgba(245,158,11,.09), transparent 58%),
    #f4f6f8;
}
html, body, .stApp, .stApp * { font-family: "Inter", "Segoe UI", system-ui, -apple-system, "Helvetica Neue", sans-serif; }
/* Les icones Material de Streamlit doivent conserver leur police a ligatures. */
.stApp [data-testid="stIconMaterial"], .stApp .material-symbols-rounded {
  font-family: "Material Symbols Rounded" !important;
  font-weight: normal !important; font-style: normal !important;
  font-feature-settings: "liga" !important; letter-spacing: normal !important;
  text-transform: none !important; white-space: nowrap; overflow: hidden;
}
.stApp code, .stApp pre, .stApp kbd { font-family: "Cascadia Code", "Consolas", ui-monospace, monospace !important; }
.block-container {
  padding-top: 1.5rem !important; padding-bottom: 2.2rem !important;
  padding-left: 2rem !important; padding-right: 2rem !important; max-width: 1320px;
  container-type: inline-size; container-name: vp;
}
header[data-testid="stHeader"] { background: transparent; }
/* En-tete natif : Streamlit n'y rend la barre d'outils que pour le bouton « Deplier la barre
   laterale » lorsque le menu est replie. On la laisse donc visible, mais transparente aux clics
   (seul le bouton les capte) et debarrassee des actions natives (deploiement, menu, statut). */
[data-testid="stToolbar"] { pointer-events: none !important; background: transparent !important; }
[data-testid="stToolbar"] [data-testid="stExpandSidebarButton"] {
  pointer-events: auto !important;
  border-radius: 10px !important;
  background: #ffffff !important;
  border: 1px solid var(--vp-line) !important;
  box-shadow: 0 2px 10px rgba(15, 23, 42, .10) !important;
  transition: background .15s ease, border-color .15s ease;
}
[data-testid="stToolbar"] [data-testid="stExpandSidebarButton"]:hover {
  background: var(--vp-teal-50) !important; border-color: var(--vp-teal) !important;
}
[data-testid="stToolbar"] [data-testid="stExpandSidebarButton"] span { color: var(--vp-teal) !important; }
[data-testid="stDecoration"], [data-testid="stStatusWidget"], [data-testid="stMainMenu"],
[data-testid="stAppDeployButton"], [data-testid="stToolbarActions"] { display: none !important; }
/* Menu replie : on degage le haut du contenu pour que le bouton « Deplier » ne recouvre pas le titre. */
.stApp:has([data-testid="stExpandSidebarButton"]) .block-container { padding-top: 3.65rem !important; }
#MainMenu, footer { visibility: hidden; }
h1, h2, h3, h4 { color: var(--vp-ink); letter-spacing: -0.015em; }
hr { border-color: var(--vp-line); }
a { color: var(--vp-teal); }

/* ---------- Barre laterale ---------- */
section[data-testid="stSidebar"] {
  background: linear-gradient(180deg, #0a1d28 0%, #0c2831 52%, #0e3336 100%);
  border-right: 1px solid rgba(255,255,255,.06);
}
/* Largeur fixe uniquement quand la barre est ouverte : repliee (data-collapsed="true"),
   Streamlit la reduit a 0 et le contenu principal occupe toute la largeur. */
section[data-testid="stSidebar"]:not([data-collapsed="true"]) {
  width: 288px !important; min-width: 288px !important; max-width: 288px !important;
}
section[data-testid="stSidebar"][data-collapsed="true"] { border-right: none; }
section[data-testid="stSidebar"] [data-testid="stSidebarContent"] { padding: 0.2rem 0.95rem 1.1rem; }
section[data-testid="stSidebar"] [data-testid="stSidebarHeader"] { padding: 0.5rem 0.6rem 0.1rem; height: auto; }
section[data-testid="stSidebar"] [data-testid="stSidebarCollapseButton"] button,
section[data-testid="stSidebar"] [data-testid="stSidebarCollapseButton"] span { color: #cbd5e1 !important; }
section[data-testid="stSidebar"] .stMarkdown p { color: #dbe7ec; }
section[data-testid="stSidebar"] hr { border-color: rgba(255,255,255,.1); margin: 0.85rem 0; }

section[data-testid="stSidebar"] div[data-testid="stRadioGroup"] { gap: 0.34rem; }
section[data-testid="stSidebar"] label[data-testid="stRadioOption"] {
  background: rgba(255,255,255,.045);
  border: 1px solid rgba(255,255,255,.08);
  border-radius: 12px;
  padding: 0.52rem 0.7rem !important;
  margin: 0 !important;
  width: 100%;
  transition: background .15s ease, border-color .15s ease;
  cursor: pointer;
}
section[data-testid="stSidebar"] label[data-testid="stRadioOption"]:hover { background: rgba(255,255,255,.1); }
section[data-testid="stSidebar"] label[data-testid="stRadioOption"][data-selected="true"] {
  background: linear-gradient(90deg, rgba(20,184,166,.36), rgba(20,184,166,.08)) !important;
  border-color: rgba(45,212,191,.7) !important;
  box-shadow: inset 3px 0 0 #2dd4bf;
}
section[data-testid="stSidebar"] label[data-testid="stRadioOption"] p {
  color: #e3eef2 !important; font-weight: 600; font-size: 0.9rem; line-height: 1.3;
}
section[data-testid="stSidebar"] label[data-testid="stRadioOption"][data-selected="true"] p { color: #ffffff !important; }
/* Masque la puce ronde : toute la carte fait office de bouton de navigation. */
section[data-testid="stSidebar"] label[data-testid="stRadioOption"] > div > div:first-child { display: none !important; }

section[data-testid="stSidebar"] .stButton > button,
section[data-testid="stSidebar"] .stDownloadButton > button {
  background: rgba(255,255,255,.06);
  border: 1px solid rgba(255,255,255,.14);
  color: #f1f5f9 !important;
  border-radius: 11px;
  font-weight: 600;
  font-size: 0.84rem;
  min-height: 2.35rem;
  padding: 0.3rem 0.6rem;
  box-shadow: none;
  width: 100%;
}
section[data-testid="stSidebar"] .stButton > button:hover,
section[data-testid="stSidebar"] .stDownloadButton > button:hover {
  background: rgba(45,212,191,.17); border-color: rgba(45,212,191,.55); color: #ffffff !important;
}
section[data-testid="stSidebar"] .stButton > button p,
section[data-testid="stSidebar"] .stDownloadButton > button p {
  color: inherit !important; font-weight: 600; font-size: 0.84rem;
}
section[data-testid="stSidebar"] .stButton > button[kind="primary"] {
  background: linear-gradient(135deg, #0f766e, #0d9488); border-color: #0f766e; color: #fff !important;
}
section[data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] {
  background: rgba(255,255,255,.045);
  border: 1px dashed rgba(255,255,255,.24);
  border-radius: 12px;
  padding: 0.55rem 0.55rem;
  min-height: 0;
}
section[data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] span,
section[data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] small,
section[data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] div { color: #b6c8d1 !important; font-size: 0.74rem; }
section[data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] button {
  background: rgba(255,255,255,.1); border: 1px solid rgba(255,255,255,.2);
  border-radius: 9px; color: #f8fafc !important; padding: 0.2rem 0.6rem; min-height: 1.9rem;
}
section[data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] button * { color: #f8fafc !important; }
section[data-testid="stSidebar"] [data-testid="stFileUploaderFile"] * { color: #cbd5e1 !important; }
section[data-testid="stSidebar"] .stAlert { border-radius: 11px; padding: 0.5rem 0.7rem; }
section[data-testid="stSidebar"] .stAlert p { font-size: 0.8rem; }

/* ---------- Conteneurs cartes ---------- */
div[data-testid="stVerticalBlockBorderWrapper"] {
  background: var(--vp-card);
  border: 1px solid var(--vp-line) !important;
  border-radius: 18px !important;
  padding: 1.05rem 1.15rem 1.0rem !important;
  box-shadow: 0 1px 2px rgba(15,23,42,.03), 0 16px 36px -28px rgba(15,23,42,.4);
}
div[data-testid="stVerticalBlockBorderWrapper"] div[data-testid="stVerticalBlockBorderWrapper"] {
  box-shadow: none; border-radius: 14px !important; padding: 0.85rem 0.95rem !important;
}

/* ---------- Boutons ---------- */
.stButton > button, .stDownloadButton > button, .stFormSubmitButton > button {
  border-radius: 11px; font-weight: 600; min-height: 2.5rem;
  transition: box-shadow .15s ease, background .15s ease, border-color .15s ease, color .15s ease;
}
.stButton > button p, .stDownloadButton > button p, .stFormSubmitButton > button p { font-weight: 600; }
.stButton > button[kind="secondary"], .stDownloadButton > button[kind="secondary"],
.stButton > button:not([kind]), .stDownloadButton > button:not([kind]) {
  background: #ffffff; border: 1px solid #d6dee7; color: #0f172a;
}
.stButton > button[kind="secondary"]:hover, .stDownloadButton > button[kind="secondary"]:hover,
.stButton > button:not([kind]):hover, .stDownloadButton > button:not([kind]):hover {
  border-color: #0f766e; color: #0f766e; background: #f0fdfa;
}
.stButton > button[kind="primary"], .stDownloadButton > button[kind="primary"],
.stFormSubmitButton > button[kind="primary"] {
  background: linear-gradient(135deg, #0f766e 0%, #0d9488 100%);
  border: 1px solid #0f766e; color: #ffffff;
  box-shadow: 0 10px 22px -12px rgba(15,118,110,.8);
}
.stButton > button[kind="primary"]:hover, .stDownloadButton > button[kind="primary"]:hover,
.stFormSubmitButton > button[kind="primary"]:hover {
  background: linear-gradient(135deg, #115e59 0%, #0f8f84 100%); border-color: #115e59; color: #ffffff;
}
.stButton > button:focus-visible, .stDownloadButton > button:focus-visible { outline: 2px solid #2dd4bf; outline-offset: 2px; }
.stButton > button:disabled, .stDownloadButton > button:disabled, .stFormSubmitButton > button:disabled {
  opacity: 0.5 !important; cursor: not-allowed !important; box-shadow: none !important;
}
.stButton > button:disabled:hover, .stDownloadButton > button:disabled:hover, .stFormSubmitButton > button:disabled:hover {
  box-shadow: none !important;
}

/* ---------- Onglets ---------- */
.stTabs [data-baseweb="tab-list"] { gap: 0.3rem; border-bottom: 1px solid var(--vp-line); }
.stTabs [data-baseweb="tab"] {
  height: 2.55rem; padding: 0 0.95rem; border-radius: 10px 10px 0 0;
  font-weight: 600; color: #475569;
}
.stTabs [data-baseweb="tab"]:hover { color: #0f766e; background: #f8fafc; }
.stTabs [aria-selected="true"] { color: #0f766e !important; background: #f0fdfa; }
.stTabs [data-baseweb="tab-highlight"] { background-color: #0f766e; height: 3px; border-radius: 3px; }
.stTabs [data-baseweb="tab-border"] { display: none; }

/* ---------- Formulaires ---------- */
.stTextInput input, .stNumberInput input, .stTextArea textarea { border-radius: 10px !important; }
div[data-baseweb="select"] > div { border-radius: 10px !important; }
[data-testid="stWidgetLabel"] p { font-weight: 600; color: #334155; font-size: 0.86rem; }
div[data-testid="stSlider"] [data-testid="stTickBar"] { display: none; }
[data-testid="stExpander"] details { border-radius: 13px; border: 1px solid var(--vp-line); background: #fbfcfd; }
[data-testid="stExpander"] summary { font-weight: 600; color: #334155; }
[data-testid="stDataFrame"], [data-testid="stDataEditor"] { border-radius: 12px; }
div[data-testid="stAlert"] { border-radius: 12px; }

/* ---------- En-tete de page ---------- */
.vp-entete { display: flex; align-items: center; justify-content: space-between; gap: 1rem; margin: 0.1rem 0 1.2rem; }
.vp-entete-gauche { display: flex; align-items: center; gap: 0.85rem; min-width: 0; }
.vp-entete-icone {
  width: 46px; height: 46px; border-radius: 14px; flex: none;
  background: linear-gradient(135deg, #0f766e, #14b8a6); color: #fff;
  display: flex; align-items: center; justify-content: center; font-size: 1.25rem;
  box-shadow: 0 12px 22px -12px rgba(15,118,110,.75);
}
.vp-entete h1 { font-size: 1.62rem; font-weight: 800; color: var(--vp-ink); margin: 0; padding: 0; line-height: 1.15; letter-spacing: -0.025em; }
.vp-entete p { margin: 0.2rem 0 0; color: var(--vp-muted); font-size: 0.93rem; }
.vp-entete-droite { display: flex; align-items: center; gap: 0.5rem; flex: none; }

/* ---------- KPI ---------- */
.vp-kpi-grille { display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 0.85rem; align-items: stretch; }
.vp-kpi {
  --kpi: #0f766e; --kpi-bg: #f0fdfa; --kpi-border: #ccfbf1;
  background: #ffffff; border: 1px solid var(--vp-line); border-radius: 16px;
  padding: 0.95rem 1rem 0.9rem 1.15rem; position: relative; overflow: hidden;
  box-shadow: 0 1px 2px rgba(15,23,42,.03), 0 16px 30px -26px rgba(15,23,42,.42);
  height: 100%; min-height: 108px;
}
.vp-kpi::before { content: ""; position: absolute; left: 0; top: 0; bottom: 0; width: 4px; background: var(--kpi); }
.vp-kpi-tete { display: flex; align-items: center; gap: 0.45rem; color: var(--vp-muted); font-size: 0.72rem; font-weight: 700; letter-spacing: 0.065em; text-transform: uppercase; line-height: 1.25; }
.vp-kpi-icone { width: 27px; height: 27px; border-radius: 9px; display: inline-flex; align-items: center; justify-content: center; background: var(--kpi-bg); border: 1px solid var(--kpi-border); color: var(--kpi); font-size: 0.86rem; flex: none; }
.vp-kpi-valeur { font-size: 1.62rem; font-weight: 800; color: var(--vp-ink); letter-spacing: -0.025em; line-height: 1.2; margin-top: 0.45rem; }
.vp-kpi-unite { font-size: 0.84rem; font-weight: 700; color: var(--vp-muted); margin-left: 0.22rem; letter-spacing: 0; }
.vp-kpi-sous { color: var(--vp-muted); font-size: 0.78rem; margin-top: 0.2rem; line-height: 1.35; }
.vp-kpi-ok { --kpi: #0f766e; --kpi-bg: #f0fdfa; --kpi-border: #ccfbf1; }
.vp-kpi-amber { --kpi: #d97706; --kpi-bg: #fffbeb; --kpi-border: #fde68a; }
.vp-kpi-violet { --kpi: #7c3aed; --kpi-bg: #f5f3ff; --kpi-border: #ddd6fe; }
.vp-kpi-bleu { --kpi: #2563eb; --kpi-bg: #eff6ff; --kpi-border: #bfdbfe; }
.vp-kpi-rose { --kpi: #be123c; --kpi-bg: #fff1f2; --kpi-border: #fecdd3; }

/* ---------- Pastilles ---------- */
.vp-pill { display: inline-flex; align-items: center; gap: 0.32rem; padding: 0.22rem 0.62rem; border-radius: 999px; font-size: 0.76rem; font-weight: 700; white-space: nowrap; line-height: 1.3; }
.vp-pill-ok { background: #dcfce7; color: #166534; }
.vp-pill-warn { background: #fef3c7; color: #92400e; }
.vp-pill-err { background: #fee2e2; color: #991b1b; }
.vp-pill-info { background: #e0f2fe; color: #075985; }
.vp-pill-teal { background: #ccfbf1; color: #115e59; }
.vp-pill-neutral { background: #f1f5f9; color: #475569; }

/* ---------- Titres de cartes ---------- */
.vp-carte-entete { display: flex; align-items: flex-start; gap: 0.6rem; margin-bottom: 0.55rem; }
.vp-carte-icone { width: 32px; height: 32px; border-radius: 10px; background: #f0fdfa; border: 1px solid #ccfbf1; color: #0f766e; display: inline-flex; align-items: center; justify-content: center; font-size: 0.95rem; flex: none; }
.vp-carte-titre { font-weight: 700; color: var(--vp-ink); font-size: 1.02rem; line-height: 1.3; letter-spacing: -0.01em; }
.vp-carte-sous { color: var(--vp-muted); font-size: 0.83rem; margin-top: 0.1rem; line-height: 1.4; }
.vp-muted { color: var(--vp-muted); font-size: 0.86rem; }
.vp-note { color: var(--vp-muted); font-size: 0.78rem; line-height: 1.45; }

/* ---------- Barres ---------- */
.vp-barres { display: grid; gap: 0.1rem; margin-top: 0.2rem; }
.vp-barre-ligne { display: grid; grid-template-columns: minmax(88px, 150px) 1fr minmax(70px, auto); align-items: center; gap: 0.7rem; padding: 0.28rem 0; }
.vp-barre-label { font-size: 0.85rem; font-weight: 600; color: #334155; line-height: 1.25; overflow-wrap: break-word; }
.vp-barre-piste { height: 9px; background: #eef2f6; border-radius: 999px; overflow: hidden; }
.vp-barre-remplissage { height: 100%; border-radius: 999px; background: linear-gradient(90deg, #0f766e, #2dd4bf); min-width: 4px; }
.vp-barre-valeur { font-size: 0.84rem; font-weight: 700; color: var(--vp-ink); text-align: right; white-space: nowrap; }

/* ---------- Etapes ---------- */
.vp-etapes { display: grid; gap: 0.5rem; }
.vp-etape { display: flex; gap: 0.7rem; align-items: center; padding: 0.58rem 0.7rem; border: 1px solid #e8edf2; border-radius: 13px; background: #fbfcfd; }
.vp-etape-num { width: 27px; height: 27px; border-radius: 50%; display: flex; align-items: center; justify-content: center; font-size: 0.76rem; font-weight: 800; flex: none; background: #e2e8f0; color: #475569; }
.vp-etape-fait { background: #f4fbf9; border-color: #cdeee7; }
.vp-etape-fait .vp-etape-num { background: #0f766e; color: #fff; }
.vp-etape-corps { min-width: 0; flex: 1; }
.vp-etape-titre { font-weight: 700; font-size: 0.89rem; color: var(--vp-ink); line-height: 1.3; }
.vp-etape-texte { font-size: 0.78rem; color: var(--vp-muted); line-height: 1.35; }

/* ---------- Etat vide ---------- */
.vp-vide { text-align: center; padding: 1.4rem 0.8rem 1.0rem; }
.vp-vide-icone { width: 58px; height: 58px; border-radius: 18px; margin: 0 auto 0.8rem; background: #f0fdfa; border: 1px solid #ccfbf1; display: flex; align-items: center; justify-content: center; font-size: 1.45rem; color: #0f766e; }
.vp-vide h3 { font-size: 1.06rem; font-weight: 800; color: var(--vp-ink); margin: 0 0 0.3rem; }
.vp-vide p { color: var(--vp-muted); font-size: 0.88rem; margin: 0 auto; max-width: 36rem; line-height: 1.5; }

/* ---------- Barre laterale : blocs personnalises ---------- */
.vp-marque { display: flex; align-items: center; gap: 0.65rem; padding: 0.2rem 0.15rem 0.55rem; }
.vp-marque-nom { font-size: 1.28rem; font-weight: 800; letter-spacing: -0.025em; color: #ffffff; line-height: 1; }
.vp-marque-nom span { color: #5eead4; }
.vp-marque-sous { font-size: 0.64rem; color: #94a3b8; letter-spacing: 0.09em; text-transform: uppercase; margin-top: 0.25rem; font-weight: 600; }
.vp-side-carte { background: rgba(255,255,255,.06); border: 1px solid rgba(255,255,255,.09); border-radius: 14px; padding: 0.72rem 0.8rem 0.68rem; margin: 0.15rem 0 0.45rem; }
.vp-side-label { font-size: 0.64rem; letter-spacing: 0.11em; text-transform: uppercase; color: #7dd3c7; font-weight: 800; }
.vp-side-projet { font-size: 0.95rem; font-weight: 700; color: #ffffff; margin-top: 0.18rem; line-height: 1.28; word-break: break-word; }
.vp-side-meta { display: flex; gap: 1rem; margin-top: 0.55rem; padding-top: 0.5rem; border-top: 1px solid rgba(255,255,255,.08); }
.vp-side-meta b { display: block; color: #ffffff; font-size: 0.9rem; font-weight: 800; line-height: 1.2; }
.vp-side-meta span { color: #9fb6c2; font-size: 0.64rem; text-transform: uppercase; letter-spacing: 0.06em; font-weight: 600; }
.vp-side-titre { font-size: 0.65rem; letter-spacing: 0.13em; text-transform: uppercase; color: #7dd3c7; font-weight: 800; margin: 0.95rem 0 0.4rem; }
section[data-testid="stSidebar"] .vp-marque-sous { color: #94a3b8 !important; }
section[data-testid="stSidebar"] .vp-side-label, section[data-testid="stSidebar"] .vp-side-titre { color: #7dd3c7 !important; }
section[data-testid="stSidebar"] .vp-side-meta span { color: #9fb6c2 !important; }
section[data-testid="stSidebar"] .vp-side-meta b { color: #ffffff !important; }
section[data-testid="stSidebar"] .vp-side-projet { color: #ffffff !important; }

/* ---------- Page de connexion ---------- */
.vp-login { padding-top: 0.6rem; }
.vp-hero-badge { display: inline-flex; align-items: center; gap: 0.45rem; padding: 0.32rem 0.75rem; border-radius: 999px; background: #ffffff; border: 1px solid #dbe5e3; color: #0f766e; font-size: 0.78rem; font-weight: 700; box-shadow: 0 8px 20px -16px rgba(15,23,42,.4); }
.vp-hero-badge i { width: 7px; height: 7px; border-radius: 50%; background: #14b8a6; display: inline-block; box-shadow: 0 0 0 4px rgba(20,184,166,.18); }
.vp-hero h1 { font-size: 2.6rem; line-height: 1.07; font-weight: 800; color: var(--vp-ink); letter-spacing: -0.035em; margin: 1.15rem 0 0.9rem; }
.vp-hero h1 em { font-style: normal; color: #0f766e; }
.vp-hero p.vp-hero-texte { color: #475569; font-size: 1.02rem; line-height: 1.6; max-width: 31rem; }
.vp-hero-points { display: grid; gap: 0.62rem; margin-top: 1.35rem; }
.vp-hero-point { display: flex; gap: 0.65rem; align-items: center; font-size: 0.92rem; color: #334155; font-weight: 500; }
.vp-hero-point-icone { width: 30px; height: 30px; border-radius: 10px; background: #ffffff; border: 1px solid #d9ebe7; color: #0f766e; display: inline-flex; align-items: center; justify-content: center; font-size: 0.88rem; flex: none; box-shadow: 0 6px 14px -12px rgba(15,23,42,.4); }
.vp-hero-stats { display: flex; gap: 2rem; margin-top: 1.7rem; flex-wrap: wrap; }
.vp-hero-stat b { display: block; font-size: 1.35rem; font-weight: 800; color: var(--vp-ink); letter-spacing: -0.02em; line-height: 1.2; }
.vp-hero-stat span { font-size: 0.78rem; color: var(--vp-muted); }
.vp-connexion-titre { font-size: 1.35rem; font-weight: 800; color: var(--vp-ink); margin: 0.95rem 0 0.2rem; letter-spacing: -0.02em; }
.vp-connexion-sous { color: var(--vp-muted); font-size: 0.9rem; margin-bottom: 0.4rem; }
.vp-connexion-pied { color: var(--vp-muted); font-size: 0.8rem; text-align: center; margin-top: 0.35rem; }

/* ---------- Pied de page ---------- */
.vp-pied { margin-top: 2.0rem; padding: 1rem 0 0.3rem; border-top: 1px solid var(--vp-line); display: flex; justify-content: space-between; gap: 1rem; flex-wrap: wrap; color: var(--vp-muted); font-size: 0.78rem; }
.vp-pied b { color: var(--vp-ink); }

/* ---------- Divers ---------- */
.vp-encart { background: #f0fdfa; border: 1px solid #cdeee7; border-radius: 13px; padding: 0.8rem 0.95rem; font-size: 0.86rem; color: #134e4a; line-height: 1.5; }
.vp-encart b { color: #115e59; }
.vp-encart-amber { background: #fffbeb; border-color: #fde68a; color: #78350f; }
.vp-encart-amber b { color: #92400e; }
.vp-kv { display: grid; grid-template-columns: 1fr auto; gap: 0.35rem 0.8rem; font-size: 0.86rem; }
.vp-kv dt, .vp-kv .vp-kv-cle { color: var(--vp-muted); }
.vp-kv .vp-kv-val { font-weight: 700; color: var(--vp-ink); text-align: right; }
.vp-detail-table { width: 100%; border-collapse: collapse; font-size: 0.85rem; margin-top: 0.3rem; }
.vp-detail-table td { padding: 0.36rem 0.2rem; border-bottom: 1px solid #eef2f6; color: #334155; }
.vp-detail-table td:last-child { text-align: right; font-weight: 700; color: var(--vp-ink); white-space: nowrap; }
.vp-detail-table tr:last-child td { border-bottom: none; }
.vp-login-mobile { display: none; }

/* ---------- Guide : tableaux, formules, puces ---------- */
.vp-table { width: 100%; border-collapse: separate; border-spacing: 0; font-size: 0.84rem; margin-top: 0.3rem; border: 1px solid var(--vp-line); border-radius: 12px; overflow: hidden; }
.vp-table th { background: #f4f8f8; color: #115e59; font-weight: 700; text-align: left; padding: 0.5rem 0.65rem; font-size: 0.76rem; letter-spacing: .02em; border-bottom: 1px solid var(--vp-line); white-space: nowrap; }
.vp-table td { padding: 0.42rem 0.65rem; border-bottom: 1px solid #eef2f6; color: #334155; }
.vp-table tr:last-child td { border-bottom: none; }
.vp-table tr:nth-child(even) td { background: #fafcfd; }
.vp-table td.num, .vp-table th.num { text-align: right; font-variant-numeric: tabular-nums; }
.vp-table-wrap { overflow-x: auto; }
.vp-table-compact { font-size: 0.8rem; }
.vp-table-compact th { padding: 0.42rem 0.45rem; font-size: 0.7rem; }
.vp-table-compact td { padding: 0.36rem 0.45rem; white-space: nowrap; }
.vp-table tr.vp-total td { font-weight: 800; color: #0f172a; background: #eef7f6 !important; border-top: 1px solid #cfe5e2; }
.vp-formules { display: grid; grid-template-columns: 1fr 1fr; gap: 0.7rem; }
.vp-formule { background: #f8fafc; border: 1px solid #e6ecf2; border-radius: 14px; padding: 0.8rem 0.9rem; }
.vp-formule b { display: block; color: var(--vp-ink); font-size: 0.9rem; margin-bottom: 0.3rem; }
.vp-formule code { display: block; background: #0f172a; color: #99f6e4; border-radius: 9px; padding: 0.5rem 0.65rem; font-size: 0.82rem; font-family: "Cascadia Code", "Consolas", ui-monospace, monospace; white-space: normal; line-height: 1.5; }
.vp-formule span { display: block; color: var(--vp-muted); font-size: 0.78rem; line-height: 1.45; margin-top: 0.4rem; }
.vp-chips { display: flex; flex-wrap: wrap; gap: 0.4rem; margin-top: 0.4rem; }
.vp-chip { background: #f0fdfa; border: 1px solid #cdeee7; color: #115e59; border-radius: 9px; padding: 0.28rem 0.58rem; font-size: 0.82rem; font-weight: 700; font-variant-numeric: tabular-nums; }
.vp-liste { margin: 0.2rem 0 0; padding-left: 1.1rem; color: #334155; font-size: 0.88rem; line-height: 1.65; }
.vp-liste li { margin-bottom: 0.25rem; }
.vp-liste li::marker { color: #0f766e; }
.vp-guide-2col { display: grid; grid-template-columns: 1fr 1fr; gap: 0.9rem; }

/* ---------- Tuiles de resultat ---------- */
.vp-res-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 0.6rem; margin-top: 0.15rem; }
.vp-res { background: #f8fafc; border: 1px solid #e6ecf2; border-radius: 14px; padding: 0.72rem 0.85rem 0.7rem; min-width: 0; }
.vp-res span { display: block; font-size: 0.68rem; font-weight: 700; text-transform: uppercase; letter-spacing: 0.065em; color: var(--vp-muted); }
.vp-res b { display: block; font-size: 1.4rem; font-weight: 800; color: var(--vp-ink); letter-spacing: -0.02em; margin-top: 0.18rem; line-height: 1.15; }
.vp-res small { display: block; font-size: 0.75rem; color: var(--vp-muted); margin-top: 0.14rem; line-height: 1.35; }
.vp-res-principal { background: linear-gradient(135deg, #0f766e 0%, #0d9488 100%); border-color: #0f766e; grid-column: span 2; display: flex; flex-wrap: wrap; align-items: baseline; gap: 0.1rem 0.8rem; padding: 0.85rem 0.95rem; box-shadow: 0 14px 26px -18px rgba(15,118,110,.85); }
.vp-res-principal span { color: #ccfbf1; width: 100%; }
.vp-res-principal b { color: #ffffff; font-size: 1.95rem; margin: 0; }
.vp-res-principal small { color: #d1fae5; margin: 0; }
.vp-res-danger { background: #fef2f2; border-color: #fecaca; }
.vp-res-danger b { color: #b91c1c; }
.vp-res-danger.vp-res-principal { background: linear-gradient(135deg, #b91c1c 0%, #dc2626 100%); border-color: #b91c1c; box-shadow: 0 14px 26px -18px rgba(185,28,28,.8); }
.vp-res-danger.vp-res-principal span, .vp-res-danger.vp-res-principal small { color: #fee2e2; }
.vp-res-danger.vp-res-principal b { color: #ffffff; }
.vp-res-groupe { display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 0.6rem; }
.vp-res-groupe .vp-res-principal { grid-column: span 3; }
.vp-sous-titre-section { display: flex; align-items: center; gap: 0.55rem; font-size: 0.72rem; font-weight: 800; letter-spacing: 0.1em; text-transform: uppercase; color: #0f766e; margin: 0.9rem 0 0.45rem; }
.vp-sous-titre-section::after { content: ""; flex: 1; height: 1px; background: #e2e8f0; }
.vp-sep { height: 1px; background: #e8edf2; margin: 0.75rem 0; }

/* ---------- Mise en page adaptative selon la largeur reellement disponible ---------- */
@container vp (max-width: 860px) {
  /* Colonnes de premier niveau (hors colonnes imbriquees) : elles s'empilent au lieu de s'ecraser. */
  [data-testid="stHorizontalBlock"]:not([data-testid="stColumn"] [data-testid="stHorizontalBlock"]) {
    flex-wrap: wrap; gap: 0.9rem 1.25rem !important;
  }
  [data-testid="stHorizontalBlock"]:not([data-testid="stColumn"] [data-testid="stHorizontalBlock"]) > [data-testid="stColumn"] {
    flex: 1 1 420px !important; width: auto !important; min-width: 0 !important;
  }
  /* Colonnes imbriquees (champs de formulaire, boutons…) : repli en 2 colonnes lisibles. */
  [data-testid="stColumn"] [data-testid="stHorizontalBlock"] { flex-wrap: wrap; gap: 0.55rem 1rem !important; }
  [data-testid="stColumn"] [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {
    flex: 1 1 170px !important; width: auto !important; min-width: 0 !important;
  }
}
@container vp (max-width: 560px) {
  [data-testid="stColumn"] [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] { flex-basis: 140px !important; }
}

@media (max-width: 900px) {
  .block-container { padding-left: 1.1rem !important; padding-right: 1.1rem !important; }
  .vp-hero h1 { font-size: 2.0rem; }
  .vp-entete h1 { font-size: 1.35rem; }
  .vp-res-groupe { grid-template-columns: 1fr 1fr; }
  .vp-res-groupe .vp-res-principal { grid-column: span 2; }
  .vp-formules, .vp-guide-2col { grid-template-columns: 1fr; }
}
</style>
"""


def injecter_css() -> None:
    """Injecte la feuille de style globale."""
    st.markdown(_CSS, unsafe_allow_html=True)

"""Generation des livrables : notes de calcul PDF, devis PDF, dossier complet et Excel."""

from __future__ import annotations

from datetime import date, datetime
from io import BytesIO
from pathlib import Path
from typing import Any, Iterable

from fpdf import FPDF
from fpdf.enums import XPos, YPos
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from . import config
from .cable import STATUT_CONFORME, libelle_pose, libelle_tension
from .load import bilan_global, courant_estime, repartition_par_type, resume_tableau
from .quote import construire_devis

ASSETS = Path(__file__).resolve().parent.parent / "assets"
LOGO_COULEUR = ASSETS / "logo.png"
LOGO_BLANC = ASSETS / "logo_blanc.png"

# Palette (RGB 0-255)
TEAL = (15, 118, 110)
TEAL_FONCE = (17, 94, 89)
TEAL_CLAIR = (214, 240, 236)
TEAL_PALE = (236, 250, 247)
AMBRE = (245, 158, 11)
ENCRE = (15, 23, 42)
ARDOISE = (71, 85, 105)
GRIS = (100, 116, 139)
BORDURE = (226, 232, 240)
FOND = (248, 250, 252)
BLANC = (255, 255, 255)
VERT = (22, 163, 74)
ROUGE = (190, 30, 45)

_REMPLACEMENTS: dict[str, str] = {
    "—": "-",
    "–": "-",
    "’": "'",
    "‘": "'",
    "“": '"',
    "”": '"',
    "…": "...",
    "€": "EUR",
    "Ω": "ohm",
    "ω": "ohm",
    "φ": "phi",
    "Φ": "phi",
    "Δ": "d",
    "δ": "d",
    "×": "x",
    "÷": "/",
    "≤": "<=",
    "≥": ">=",
    "≠": "!=",
    "→": "->",
    "•": "-",
    "œ": "oe",
    "Œ": "OE",
    "√3": "racine(3)",
    "√": "racine",
    "ρ": "rho",
    "λ": "lambda",
    "µ": "u",
    "μ": "u",
    "α": "alpha",
    "β": "beta",
    "θ": "theta",
    "π": "pi",
    "\u202f": " ",
    "\u00a0": " ",
    "\u2009": " ",
}


def sanitize(texte: Any, max_len: int | None = None) -> str:
    """Rend un texte compatible avec les polices PDF standard (latin-1)."""
    s = "" if texte is None else str(texte)
    for source, cible in _REMPLACEMENTS.items():
        s = s.replace(source, cible)
    s = s.encode("latin-1", "replace").decode("latin-1")
    if max_len is not None and len(s) > max_len:
        if max_len <= 3:
            s = s[:max_len]
        else:
            s = s[: max_len - 3].rstrip() + "..."
    return s


def _nombre(valeur: float, decimales: int = 0) -> str:
    """Nombre au format francais (espace insecable remplacee par une espace simple)."""
    return f"{float(valeur):,.{decimales}f}".replace(",", " ").replace(".", ",")


def _date_fr(valeur: Any) -> str:
    texte = str(valeur or "")
    try:
        return datetime.strptime(texte, "%Y-%m-%d").strftime("%d/%m/%Y")
    except ValueError:
        return texte or _nombre_jour()


def _nombre_jour() -> str:
    return date.today().strftime("%d/%m/%Y")


def _texte_oui_non(valeur: bool) -> str:
    return "Oui" if valeur else "Non"


# ---------------------------------------------------------------------------
# Document PDF
# ---------------------------------------------------------------------------


class _Doc(FPDF):
    """Document PDF VoltPlan : en-tete, pied de page et primitives de mise en page."""

    def __init__(self, orientation: str = "P", titre: str = "Dossier technique") -> None:
        super().__init__(orientation=orientation, unit="mm", format="A4")
        self.titre_doc = titre
        self.sans_entete = False
        self.set_auto_page_break(auto=True, margin=18)
        self.set_margins(12, 12, 12)
        self.set_title(f"{config.APP_NAME} - {titre}")
        self.set_author(config.APP_NAME)
        self.set_creator(f"{config.APP_NAME} {config.APP_VERSION}")
        self.set_subject(titre)
        self.alias_nb_pages()

    @property
    def largeur_utile(self) -> float:
        return self.w - self.l_margin - self.r_margin

    # -- Filet de securite : tout texte passant par cell/multi_cell est nettoye ---
    def cell(self, w=None, h=None, text="", *args, **kwargs):  # type: ignore[override]
        if isinstance(text, str):
            text = sanitize(text)
        return super().cell(w, h, text, *args, **kwargs)

    def multi_cell(self, w, h=None, text="", *args, **kwargs):  # type: ignore[override]
        if isinstance(text, str):
            text = sanitize(text)
        return super().multi_cell(w, h, text, *args, **kwargs)

    # -- En-tete / pied de page ------------------------------------------------
    def header(self) -> None:  # noqa: D401
        if self.sans_entete:
            return
        if LOGO_COULEUR.exists():
            self.image(str(LOGO_COULEUR), x=self.l_margin, y=7, h=9)
        self.set_xy(self.l_margin, 7.5)
        self.set_font("Helvetica", "B", 10)
        self.set_text_color(*ENCRE)
        self.cell(0, 4.5, sanitize(self.titre_doc), align="R", new_x=XPos.RIGHT, new_y=YPos.TOP)
        self.set_xy(self.l_margin, 12.3)
        self.set_font("Helvetica", "", 8)
        self.set_text_color(*GRIS)
        self.cell(0, 4.5, f"Édité le {_nombre_jour()}", align="R", new_x=XPos.RIGHT, new_y=YPos.TOP)
        self.set_draw_color(*TEAL)
        self.set_line_width(0.35)
        self.line(self.l_margin, 19.5, self.w - self.r_margin, 19.5)
        self.set_y(24)

    def footer(self) -> None:
        if self.sans_entete:
            return
        self.set_draw_color(*BORDURE)
        self.set_line_width(0.15)
        self.line(self.l_margin, self.h - 13, self.w - self.r_margin, self.h - 13)
        self.set_y(-11.5)
        self.set_font("Helvetica", "", 7.3)
        self.set_text_color(*GRIS)
        largeur_gauche = self.largeur_utile - 30
        self.cell(
            largeur_gauche,
            4.5,
            sanitize(
                f"{config.APP_NAME} - {config.APP_TAGLINE}  |  Document généré automatiquement, "
                "à valider par un professionnel"
            ),
        )
        self.cell(30, 4.5, f"Page {self.page_no()} / {{nb}}", align="R")

    # -- Primitives ------------------------------------------------------------
    def verifier_place(self, hauteur: float) -> None:
        """Ajoute une page si le bloc a venir ne tient pas dans la page courante."""
        if self.get_y() + hauteur > self.h - self.b_margin:
            self.add_page()

    def titre_section(self, titre: str, sous_titre: str | None = None) -> None:
        self.set_font("Helvetica", "B", 15)
        self.set_text_color(*TEAL_FONCE)
        self.cell(0, 8, sanitize(titre), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        if sous_titre:
            self.set_font("Helvetica", "", 8.4)
            self.set_text_color(*ARDOISE)
            self.multi_cell(0, 4.3, sanitize(sous_titre), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.ln(1.8)

    def sous_titre(self, texte: str, taille: float = 10.5) -> None:
        self.verifier_place(14)
        self.ln(1.4)
        self.set_font("Helvetica", "B", taille)
        self.set_text_color(*ENCRE)
        self.cell(0, 6, sanitize(texte), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.ln(1.0)

    def para(self, texte: str, taille: float = 8.4, couleur: tuple[int, int, int] = ARDOISE,
             style: str = "", interligne: float = 4.2) -> None:
        self.set_font("Helvetica", style, taille)
        self.set_text_color(*couleur)
        self.multi_cell(0, interligne, sanitize(texte), new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    def puce(self, texte: str, taille: float = 8.2, couleur: tuple[int, int, int] = ARDOISE) -> None:
        self.set_font("Helvetica", "", taille)
        self.set_text_color(*couleur)
        x0 = self.l_margin
        self.set_xy(x0, self.get_y())
        self.set_fill_color(*TEAL)
        y = self.get_y()
        self.ellipse(x0 + 0.6, y + 1.2, 1.5, 1.5, style="F")
        self.set_xy(x0 + 4, y)
        self.multi_cell(self.largeur_utile - 4, 4.1, sanitize(texte), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.ln(0.4)

    def bandeau(self, texte: str, fond: tuple[int, int, int] = TEAL,
                couleur: tuple[int, int, int] = BLANC, taille: float = 9.0,
                hauteur: float = 8.6, gras: bool = True, align: str = "C") -> None:
        self.verifier_place(hauteur + 3)
        y0 = self.get_y()
        self.set_fill_color(*fond)
        self.rect(self.l_margin, y0, self.largeur_utile, hauteur, style="F",
                  round_corners=True, corner_radius=1.6)
        self.set_xy(self.l_margin + 2.5, y0)
        self.set_font("Helvetica", "B" if gras else "", taille)
        self.set_text_color(*couleur)
        self.cell(self.largeur_utile - 5, hauteur, sanitize(texte), align=align)
        self.set_xy(self.l_margin, y0 + hauteur + 2.6)

    def encadre_infos(self, paires: Iterable[tuple[str, Any]]) -> None:
        paires = list(paires)
        colonnes = 2
        lignes = (len(paires) + colonnes - 1) // colonnes
        hauteur = lignes * 5.4 + 4.0
        self.verifier_place(hauteur + 3)
        y0 = self.get_y()
        self.set_fill_color(*FOND)
        self.set_draw_color(*BORDURE)
        self.set_line_width(0.15)
        self.rect(self.l_margin, y0, self.largeur_utile, hauteur, style="DF",
                  round_corners=True, corner_radius=1.6)
        col_w = self.largeur_utile / colonnes
        for index, (label, valeur) in enumerate(paires):
            col = index % colonnes
            ligne = index // colonnes
            x = self.l_margin + 3.0 + col * col_w
            y = y0 + 2.6 + ligne * 5.4
            self.set_xy(x, y)
            self.set_font("Helvetica", "B", 7.0)
            self.set_text_color(*GRIS)
            self.cell(23, 4.4, sanitize(label.upper()))
            self.set_font("Helvetica", "", 8.4)
            self.set_text_color(*ENCRE)
            max_chars = max(8, int((col_w - 28) / (8.4 * 0.185)))
            self.cell(col_w - 28, 4.4, sanitize(valeur if valeur not in (None, "") else "-", max_chars))
        self.set_xy(self.l_margin, y0 + hauteur + 3.2)

    def bloc_kpi(self, items: Iterable[tuple[str, Any, str]], hauteur: float = 17.5) -> None:
        items = list(items)
        if not items:
            return
        self.verifier_place(hauteur + 4)
        n = len(items)
        espace = 3.0
        w = (self.largeur_utile - espace * (n - 1)) / n
        y0 = self.get_y()
        for i, (label, valeur, unite) in enumerate(items):
            x = self.l_margin + i * (w + espace)
            self.set_fill_color(*FOND)
            self.set_draw_color(*BORDURE)
            self.set_line_width(0.15)
            self.rect(x, y0, w, hauteur, style="DF", round_corners=True, corner_radius=1.6)
            self.set_fill_color(*TEAL)
            self.rect(x, y0 + 2.5, 1.3, hauteur - 5, style="F")
            self.set_xy(x + 3.2, y0 + 2.0)
            self.set_font("Helvetica", "B", 6.4)
            self.set_text_color(*GRIS)
            self.cell(w - 4.5, 4.0, sanitize(label.upper(), max(4, int((w - 5) / (6.4 * 0.21)))))
            self.set_xy(x + 3.2, y0 + 6.4)
            self.set_font("Helvetica", "B", 13.0)
            self.set_text_color(*TEAL_FONCE)
            texte = f"{valeur} {unite}".strip()
            self.cell(w - 4.5, 8.0, sanitize(texte, max(4, int((w - 6) / (13.0 * 0.19)))))
        self.set_xy(self.l_margin, y0 + hauteur + 3.2)

    def tableau(
        self,
        headers: list[str],
        rows: list[list[Any]],
        widths: list[float],
        aligns: list[str] | None = None,
        font_size: float = 7.8,
        header_size: float = 7.3,
        hauteur: float = 6.2,
        couleur_cellules: dict[int, dict[int, tuple[int, int, int]]] | None = None,
        lignes_gras: set[int] | None = None,
        ligne_total: str | None = None,
    ) -> None:
        """Dessine un tableau avec repetition automatique de l'entete."""
        total = sum(widths)
        if total <= 0:
            return
        largeur = self.largeur_utile
        if abs(total - largeur) > 0.1:
            widths = [w * largeur / total for w in widths]
        aligns = aligns or ["L"] * len(headers)
        couleur_cellules = couleur_cellules or {}
        lignes_gras = lignes_gras or set()
        h_entete = hauteur + 1.1

        def entete() -> None:
            y0 = self.get_y()
            x = self.l_margin
            self.set_fill_color(*TEAL)
            for w, texte, align in zip(widths, headers, aligns):
                self.rect(x, y0, w, h_entete, style="F")
                self.set_xy(x, y0)
                self.set_font("Helvetica", "B", header_size)
                self.set_text_color(*BLANC)
                self.cell(w, h_entete, sanitize(texte), align=align)
                x += w
            self.set_xy(self.l_margin, y0 + h_entete)

        if self.get_y() + h_entete + hauteur > self.h - self.b_margin:
            self.add_page()
        entete()

        for index, ligne in enumerate(rows):
            if self.get_y() + hauteur > self.h - self.b_margin:
                self.add_page()
                entete()
            y0 = self.get_y()
            fond = (FOND if index % 2 == 0 else BLANC)
            self.set_fill_color(*fond)
            self.set_draw_color(*BORDURE)
            self.set_line_width(0.1)
            self.rect(self.l_margin, y0, sum(widths), hauteur, style="DF")
            style = "B" if index in lignes_gras else ""
            x = self.l_margin
            for i, (w, valeur, align) in enumerate(zip(widths, ligne, aligns)):
                if i > 0:
                    self.rect(x, y0, w, hauteur, style="D")
                couleur = couleur_cellules.get(index, {}).get(i, ENCRE)
                self.set_text_color(*couleur)
                self.set_font("Helvetica", style, font_size)
                max_chars = max(3, int((w - 1.6) / (font_size * 0.188)))
                self.set_xy(x + 0.8, y0)
                self.cell(w - 1.6, hauteur, sanitize(valeur, max_chars), align=align)
                x += w
            self.set_xy(self.l_margin, y0 + hauteur)

        if ligne_total:
            if self.get_y() + hauteur + 0.8 > self.h - self.b_margin:
                self.add_page()
                entete()
            y0 = self.get_y()
            self.set_fill_color(*TEAL_CLAIR)
            self.set_draw_color(*TEAL)
            self.set_line_width(0.15)
            self.rect(self.l_margin, y0, sum(widths), hauteur + 0.8, style="DF")
            self.set_xy(self.l_margin + 2, y0)
            self.set_font("Helvetica", "B", font_size)
            self.set_text_color(*TEAL_FONCE)
            self.cell(sum(widths) - 4, hauteur + 0.8, sanitize(ligne_total), align="R")
            self.set_xy(self.l_margin, y0 + hauteur + 0.8)
        self.ln(2.2)


# ---------------------------------------------------------------------------
# Blocs de contenu
# ---------------------------------------------------------------------------


def _infos_projet(projet: dict[str, Any]) -> list[tuple[str, Any]]:
    infos = projet.get("infos", {})
    return [
        ("Projet", infos.get("nom") or "-"),
        ("Client", infos.get("client") or "-"),
        ("Référence", infos.get("reference") or "-"),
        ("Date", _date_fr(infos.get("date"))),
        ("Auteur", infos.get("auteur") or "-"),
        ("Devise", config.DEVISE),
    ]


def _notes_methodologiques(doc: _Doc) -> None:
    doc.sous_titre("Hypothèses et méthode de calcul", 9.5)
    doc.puce(
        "Section retenue : plus petite section normalisée vérifiant simultanément Iz corrigée ≥ In, "
        "chute de tension ≤ seuil de l'usage, section minimale réglementaire et, si renseignée, "
        "contrainte thermique adiabatique S ≥ Icc × √t / k."
    )
    doc.puce(
        "Courant admissible : valeurs de référence NF C 15-100 (conducteurs cuivre, 3 conducteurs chargés, "
        "30 °C) pondérées par la température ambiante, le groupement de circuits, la nature du conducteur "
        "(Cu = 1,00 ; Al = 0,78) et la majoration monophasé (2 conducteurs chargés : 1,15)."
    )
    doc.puce(
        "Chute de tension : ΔU = b × L × Ib × (ρ·cos φ / S + λ·sin φ), avec b = 2 en monophasé, "
        "b = √3 en triphasé, ρ(Cu) = 0,0225 Ω·mm²/m, ρ(Al) = 0,036 Ω·mm²/m et λ = 0,08 mΩ/m."
    )
    doc.puce(
        "Seuils de chute de tension : éclairage 3 %, prises et usages divers 5 %, alimentation de tableau 2 %. "
        "Vérification adiabatique : k = 115 (Cu/PVC), 143 (Cu/PR), 76 (Al/PVC), 94 (Al/PR)."
    )
    doc.puce(
        "Les prix unitaires sont des ordres de grandeur indicatifs à confirmer par consultation fournisseurs. "
        "Ce document est une aide à la conception et ne dispense pas d'une étude validée par un professionnel."
    )


def _draw_cables(doc: _Doc, projet: dict[str, Any]) -> None:
    cables = projet.get("cables", [])
    doc.titre_section(
        "Note de calcul — Carnet de câbles",
        f"{len(cables)} départ(s) — courant admissible, chute de tension et contrainte thermique",
    )
    doc.encadre_infos(_infos_projet(projet))
    if not cables:
        doc.para("Aucun départ câble n'est enregistré dans ce projet.")
        return

    nb_conformes = sum(1 for c in cables if c["resultat"].get("statut") == STATUT_CONFORME)
    p_totale = sum(float(c["entree"].get("puissance_w", 0.0)) for c in cables)
    section_max = max(float(c["resultat"].get("section_mm2", 0.0)) for c in cables)
    du_max_reel = max(float(c["resultat"].get("du_pct", 0.0)) for c in cables)
    doc.bloc_kpi(
        [
            ("Départs", len(cables), ""),
            ("Conformes", f"{nb_conformes}/{len(cables)}", ""),
            ("Puissance installée", _nombre(p_totale / 1000.0, 1), "kW"),
            ("Section maximale", _nombre(section_max, 1), "mm²"),
            ("ΔU max relevée", _nombre(du_max_reel, 2), "%"),
        ]
    )

    rows: list[list[Any]] = []
    couleurs: dict[int, dict[int, tuple[int, int, int]]] = {}
    for i, cable in enumerate(cables):
        e, r = cable["entree"], cable["resultat"]
        conforme = r.get("statut") == STATUT_CONFORME
        rows.append(
            [
                e.get("tableau", ""),
                e.get("repere", ""),
                e.get("type_cable", ""),
                libelle_tension(e.get("tension", "")),
                _nombre(e.get("longueur_m", 0), 0),
                _nombre(e.get("puissance_w", 0), 0),
                _nombre(e.get("cos_phi", 0), 2),
                _nombre(r.get("ib_a", 0), 1),
                _nombre(r.get("in_a") or 0, 0),
                _nombre(r.get("iz_corrigee_a", 0), 1),
                f"{_nombre(r.get('section_mm2', 0), 1)} mm²",
                _nombre(r.get("du_pct", 0), 2),
                "Conforme" if conforme else "À revoir",
            ]
        )
        couleurs[i] = {10: TEAL_FONCE, 12: VERT if conforme else ROUGE}

    headers = [
        "Tableau", "Repère", "Type de câble", "Tension", "L (m)", "P (W)", "cos φ",
        "Ib (A)", "In (A)", "Iz (A)", "Section", "ΔU (%)", "Statut",
    ]
    widths = [30, 44, 48, 19, 12, 16, 11, 13, 13, 13, 16, 14, 24]
    aligns = ["L", "L", "L", "C", "R", "R", "C", "R", "R", "R", "C", "C", "C"]
    doc.tableau(headers, rows, widths, aligns, font_size=7.6, header_size=7.0,
                couleur_cellules=couleurs, hauteur=6.0)
    doc.ln(1.5)
    doc.para(
        "Lecture : Ib = courant d'emploi ; In = calibre du disjoncteur retenu ; Iz = courant admissible "
        "corrigé de la section retenue ; ΔU = chute de tension cumulée du départ.",
        taille=7.8, couleur=GRIS, style="I",
    )
    doc.ln(1.0)
    _notes_methodologiques(doc)


def _draw_bilan(doc: _Doc, projet: dict[str, Any]) -> None:
    tableaux: dict[str, list[dict[str, Any]]] = projet.get("tableaux", {})
    reglages = projet.get("reglages", {})
    ks = float(reglages.get("ks", 0.8))
    cos_phi = float(reglages.get("cos_phi", 0.85))
    tension = reglages.get("tension_generale", "400 V — Triphasé")
    bilan = bilan_global(tableaux, ks, cos_phi, tension)

    doc.titre_section(
        "Bilan de puissance",
        "Architecture multi-tableaux, coefficients d'utilisation et foisonnement global",
    )
    doc.encadre_infos(_infos_projet(projet))
    if not tableaux or bilan["p_installee_w"] <= 0:
        doc.para("Aucun circuit n'est enregistré dans les tableaux de ce projet.")
        return

    doc.bloc_kpi(
        [
            ("Puissance installée", _nombre(bilan["p_installee_w"] / 1000.0, 1), "kW"),
            ("Puissance absorbée", _nombre(bilan["p_absorbe_w"] / 1000.0, 1), "kW"),
            ("Puissance appelée", _nombre(bilan["p_appelee_w"] / 1000.0, 1), "kW"),
            ("Puissance apparente", _nombre(bilan["s_kva"], 1), "kVA"),
            ("Courant de pointe", _nombre(bilan["i_pointe_a"], 1), "A"),
        ]
    )

    for nom, circuits in tableaux.items():
        if not circuits:
            continue
        doc.verifier_place(34)
        doc.sous_titre(f"Tableau {nom}", 10.0)
        rows: list[list[Any]] = []
        for c in circuits:
            p_inst = c["quantite"] * c["puissance_w"]
            p_abs = p_inst * c["ku"]
            rows.append(
                [
                    c["nom"], c["type"], c["quantite"], _nombre(c["puissance_w"], 0),
                    _nombre(p_inst, 0), _nombre(c["ku"], 2), _nombre(p_abs, 0),
                    _nombre(courant_estime(p_abs, tension, cos_phi), 1),
                ]
            )
        r = resume_tableau(circuits)
        doc.tableau(
            ["Circuit", "Type d'usage", "Qté", "P unit. (W)", "P installée (W)", "Ku",
             "P absorbée (W)", "I estimé (A)"],
            rows,
            [72, 58, 15, 26, 30, 16, 32, 24],
            ["L", "L", "C", "R", "R", "C", "R", "R"],
            font_size=7.6, header_size=7.0, hauteur=5.8,
        )
        doc.bandeau(
            f"Sous-total {nom} :  P installée = {_nombre(r['p_installee_w'] / 1000.0, 2)} kW   |   "
            f"P absorbée = {_nombre(r['p_absorbe_w'] / 1000.0, 2)} kW   |   "
            f"I estimé = {_nombre(courant_estime(r['p_absorbe_w'], tension, cos_phi), 1)} A",
            fond=TEAL_PALE, couleur=TEAL_FONCE, taille=8.2, hauteur=7.4,
        )
        doc.ln(1.5)

    doc.sous_titre("Synthèse globale (niveau TGBT)", 10.5)
    lignes = bilan["tableaux"]
    rows_syn = [
        [
            l["tableau"], l["nb_circuits"], l["nb_departs"],
            _nombre(l["p_installee_w"] / 1000.0, 2), _nombre(l["p_absorbe_w"] / 1000.0, 2),
            _nombre(l["part_pct"], 1), _nombre(l["courant_estime_a"], 1),
        ]
        for l in lignes
    ]
    doc.tableau(
        ["Tableau", "Circuits", "Départs", "P installée (kW)", "P absorbée (kW)", "Part (%)", "I estimé (A)"],
        rows_syn,
        [80, 24, 24, 38, 38, 28, 41],
        ["L", "C", "C", "R", "R", "R", "R"],
        font_size=7.8, header_size=7.2, hauteur=6.0,
        ligne_total=(
            f"TOTAL : {_nombre(bilan['p_installee_w'] / 1000.0, 2)} kW installés   |   "
            f"{_nombre(bilan['p_absorbe_w'] / 1000.0, 2)} kW absorbés"
        ),
    )
    doc.verifier_place(26)
    calibre = bilan["calibre_principal_a"]
    texte_calibre = f"{_nombre(calibre, 0)} A" if calibre else "à définir"
    doc.bandeau(
        f"Puissance appelée (Ks = {_nombre(ks, 2)}) : {_nombre(bilan['p_appelee_w'] / 1000.0, 1)} kW   •   "
        f"Puissance apparente (cos φ = {_nombre(cos_phi, 2)}) : {_nombre(bilan['s_kva'], 1)} kVA   •   "
        f"Courant de pointe : {_nombre(bilan['i_pointe_a'], 1)} A   •   Calibre de tête suggéré : {texte_calibre}",
        taille=8.4, hauteur=9.0,
    )
    doc.para(
        f"Hypothèses : réseau {libelle_tension(tension)}, facteur de puissance global cos φ = {_nombre(cos_phi, 2)}, "
        f"coefficient de foisonnement global Ks = {_nombre(ks, 2)}. "
        "P appelée = P absorbée totale × Ks ; S = P appelée / cos φ ; I = S / (√3 × U) en triphasé.",
        taille=7.8, couleur=GRIS, style="I",
    )
    doc.ln(1.5)

    repartition = repartition_par_type(tableaux)
    if repartition:
        doc.sous_titre("Répartition de la puissance absorbée par usage", 9.8)
        rows_type = [
            [r["type"], _nombre(r["p_absorbe_w"] / 1000.0, 2), _nombre(r["part_pct"], 1)]
            for r in repartition
        ]
        doc.tableau(
            ["Type d'usage", "P absorbée (kW)", "Part (%)"],
            rows_type,
            [120, 76, 77],
            ["L", "R", "R"],
            font_size=7.8, header_size=7.2, hauteur=5.8,
        )


def _draw_devis(doc: _Doc, projet: dict[str, Any], devis: dict[str, Any]) -> None:
    doc.titre_section(
        "Devis estimatif — Nomenclature et chiffrage",
        "Quantitatif des fournitures estimé à partir du carnet de câbles et du bilan de puissance",
    )
    infos = projet.get("infos", {})
    paires = _infos_projet(projet)
    doc.encadre_infos(paires)

    df = devis["df"]
    totaux = devis["totaux"]
    if df.empty:
        doc.para("Aucune ligne à chiffrer : ajoutez des départs ou des circuits au projet.")
        return

    rows: list[list[Any]] = []
    for _, ligne in df.iterrows():
        total_ligne = float(ligne["Quantité"]) * float(ligne["PU HT"])
        rows.append(
            [
                ligne["Catégorie"],
                ligne["Désignation"],
                ligne["Unité"],
                _nombre(ligne["Quantité"], 2),
                _nombre(ligne["PU HT"], 2),
                _nombre(total_ligne, 2),
            ]
        )
    doc.tableau(
        ["Catégorie", "Désignation", "Unité", "Quantité", "P.U. HT", "Total HT"],
        rows,
        [24, 76, 14, 18, 25, 29],
        ["L", "L", "C", "R", "R", "R"],
        font_size=7.8, header_size=7.2, hauteur=5.9,
    )
    doc.ln(1.5)

    # Bloc totaux (a droite) et conditions (a gauche).
    h_bloc = 43.0
    doc.verifier_place(h_bloc + 6)
    y0 = doc.get_y()
    largeur_box = 82.0
    x_box = doc.w - doc.r_margin - largeur_box
    doc.set_xy(doc.l_margin, y0)
    doc.set_font("Helvetica", "B", 8.6)
    doc.set_text_color(*ENCRE)
    doc.cell(90, 5, "Conditions", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    doc.set_font("Helvetica", "", 7.6)
    doc.set_text_color(*ARDOISE)
    conditions = [
        f"Devis établi le {_nombre_jour()} — validité 30 jours.",
        f"Devise : {config.DEVISE}. TVA appliquée : {_nombre(totaux['tva_pct'], 1)} %.",
        "Prix des fournitures indicatifs, à confirmer par devis fournisseurs.",
        "Hors main-d'œuvre, installation et raccordement sauf ligne libre ajoutée.",
        "Document d'aide au chiffrage, à valider par un professionnel.",
    ]
    for c in conditions:
        doc.set_xy(doc.l_margin, doc.get_y())
        doc.multi_cell(90, 3.9, sanitize(f"- {c}"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    lignes_totaux = [
        ("Total brut HT", totaux["brut_ht"], False),
        (f"Remise ({_nombre(totaux['remise_pct'], 1)} %)", -totaux["remise"] if totaux["remise"] else 0.0, False),
        ("Net HT", totaux["net_ht"], True),
        (f"TVA ({_nombre(totaux['tva_pct'], 1)} %)", totaux["tva"], False),
    ]
    y = y0
    for label, montant, gras in lignes_totaux:
        doc.set_xy(x_box, y)
        doc.set_font("Helvetica", "B" if gras else "", 8.6)
        doc.set_text_color(*ENCRE if gras else ARDOISE)
        doc.cell(largeur_box * 0.52, 6.2, sanitize(label))
        doc.set_font("Helvetica", "B" if gras else "", 8.6)
        doc.set_text_color(*ENCRE)
        doc.cell(largeur_box * 0.48, 6.2, sanitize(_nombre(montant, 2)), align="R")
        y += 6.2
    doc.set_fill_color(*TEAL)
    doc.rect(x_box, y + 1.2, largeur_box, 10.0, style="F", round_corners=True, corner_radius=1.8)
    doc.set_xy(x_box + 3, y + 1.2)
    doc.set_font("Helvetica", "B", 10.0)
    doc.set_text_color(*BLANC)
    doc.cell(largeur_box * 0.5, 10.0, "TOTAL TTC")
    doc.set_font("Helvetica", "B", 11.0)
    doc.cell(largeur_box * 0.5 - 3, 10.0, sanitize(f"{_nombre(totaux['ttc'], 2)} {config.DEVISE}"), align="R")

    doc.set_xy(doc.l_margin, max(y + 16.0, y0 + 46.0))
    doc.ln(3.0)

    # Signatures.
    doc.verifier_place(24)
    y_sig = doc.get_y() + 2
    doc.set_font("Helvetica", "B", 8.4)
    doc.set_text_color(*ENCRE)
    doc.set_xy(doc.l_margin, y_sig)
    doc.cell(80, 5, sanitize("Le client — bon pour accord"))
    doc.set_xy(doc.w - doc.r_margin - 80, y_sig)
    doc.cell(80, 5, sanitize("L'entreprise"))
    doc.set_draw_color(*BORDURE)
    doc.line(doc.l_margin, y_sig + 17, doc.l_margin + 78, y_sig + 17)
    doc.line(doc.w - doc.r_margin - 78, y_sig + 17, doc.w - doc.r_margin, y_sig + 17)
    doc.set_font("Helvetica", "", 7.6)
    doc.set_text_color(*GRIS)
    doc.set_xy(doc.l_margin, y_sig + 18)
    doc.cell(80, 4, sanitize("Date et signature précédées de la mention « Bon pour accord »"))
    doc.set_xy(doc.w - doc.r_margin - 80, y_sig + 18)
    doc.cell(80, 4, sanitize("Cachet et signature"))


def _page_de_garde(doc: _Doc, projet: dict[str, Any], devis: dict[str, Any]) -> None:
    infos = projet.get("infos", {})
    w, h = doc.w, doc.h
    # Bandeau superieur.
    doc.set_fill_color(*TEAL_FONCE)
    doc.rect(0, 0, w, 148, style="F")
    doc.set_fill_color(20, 128, 120)
    doc.ellipse(w - 72, -38, 118, 118, style="F")
    doc.set_fill_color(16, 108, 104)
    doc.ellipse(w - 34, 96, 78, 78, style="F")
    doc.set_fill_color(*AMBRE)
    doc.rect(0, 148, w, 3.2, style="F")

    if LOGO_BLANC.exists():
        doc.image(str(LOGO_BLANC), x=18, y=18, h=13)
    doc.set_xy(18, 62)
    doc.set_font("Helvetica", "B", 10.5)
    doc.set_text_color(190, 242, 233)
    doc.cell(150, 6, "DOSSIER TECHNIQUE ÉLECTRIQUE")
    doc.set_xy(18, 72)
    doc.set_font("Helvetica", "B", 27)
    doc.set_text_color(*BLANC)
    doc.multi_cell(160, 12, "Note de calcul\net chiffrage estimatif", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    doc.set_xy(18, 108)
    doc.set_font("Helvetica", "", 10)
    doc.set_text_color(204, 251, 241)
    doc.cell(
        160, 6,
        "Carnet de câbles  •  Bilan de puissance  •  Nomenclature & devis  •  Outils d'ingénierie",
    )

    # Bloc projet.
    doc.set_xy(18, 166)
    doc.set_font("Helvetica", "B", 8.2)
    doc.set_text_color(*TEAL)
    doc.cell(120, 5, "PROJET")
    doc.set_xy(18, 172)
    doc.set_font("Helvetica", "B", 20)
    doc.set_text_color(*ENCRE)
    doc.multi_cell(174, 9, sanitize(infos.get("nom") or "Projet sans nom"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    doc.ln(2)

    doc.encadre_infos(_infos_projet(projet))

    bilan = bilan_global(
        projet.get("tableaux", {}),
        float(projet.get("reglages", {}).get("ks", 0.8)),
        float(projet.get("reglages", {}).get("cos_phi", 0.85)),
        projet.get("reglages", {}).get("tension_generale", "400 V — Triphasé"),
    )
    totaux = devis["totaux"]
    doc.bloc_kpi(
        [
            ("Départs câblés", len(projet.get("cables", [])), ""),
            ("Puissance appelée", _nombre(bilan["p_appelee_w"] / 1000.0, 1), "kW"),
            ("Puissance estimée", _nombre(bilan["s_kva"], 1), "kVA"),
            ("Budget matériel HT", _nombre(totaux["net_ht"], 0), config.DEVISE),
        ],
        hauteur=19.0,
    )

    doc.set_xy(18, 268)
    doc.set_font("Helvetica", "", 7.8)
    doc.set_text_color(*GRIS)
    doc.multi_cell(
        174, 4.2,
        sanitize(
            f"Document généré le {_nombre_jour()} avec {config.APP_NAME} {config.APP_VERSION}. "
            "Outil d'aide à la conception : les résultats doivent être vérifiés et validés par un professionnel "
            "qualifié avant toute réalisation."
        ),
        new_x=XPos.LMARGIN, new_y=YPos.NEXT,
    )


# ---------------------------------------------------------------------------
# API publique
# ---------------------------------------------------------------------------


def _sortie(doc: _Doc) -> bytes:
    resultat = doc.output()
    return bytes(resultat) if resultat is not None else b""


def rapport_cables_pdf(projet: dict[str, Any]) -> bytes:
    """Note de calcul PDF du carnet de câbles."""
    doc = _Doc("L", "Note de calcul — Carnet de câbles")
    doc.add_page()
    _draw_cables(doc, projet)
    return _sortie(doc)


def rapport_bilan_pdf(projet: dict[str, Any]) -> bytes:
    """Bilan de puissance PDF."""
    doc = _Doc("L", "Bilan de puissance")
    doc.add_page()
    _draw_bilan(doc, projet)
    return _sortie(doc)


def devis_pdf(projet: dict[str, Any], devis: dict[str, Any] | None = None) -> bytes:
    """Devis estimatif PDF."""
    devis = devis or construire_devis(projet)
    doc = _Doc("P", "Devis estimatif")
    doc.add_page()
    _draw_devis(doc, projet, devis)
    return _sortie(doc)


def rapport_complet_pdf(projet: dict[str, Any], devis: dict[str, Any] | None = None) -> bytes:
    """Dossier technique complet : page de garde, câbles, bilan et devis."""
    devis = devis or construire_devis(projet)
    doc = _Doc("P", "Dossier technique électrique")
    doc.sans_entete = True
    doc.add_page()
    _page_de_garde(doc, projet, devis)
    doc.sans_entete = False
    if projet.get("cables"):
        doc.add_page()
        _draw_cables(doc, projet)
    if any(projet.get("tableaux", {}).values()):
        doc.add_page()
        _draw_bilan(doc, projet)
    if not devis["df"].empty:
        doc.add_page()
        _draw_devis(doc, projet, devis)
    return _sortie(doc)


# ---------------------------------------------------------------------------
# Classeur Excel
# ---------------------------------------------------------------------------


def _excel_entete(ws, ligne: int, headers: list[str], largeurs: list[float] | None = None) -> None:
    for i, texte in enumerate(headers, start=1):
        cell = ws.cell(row=ligne, column=i, value=texte)
        cell.font = Font(bold=True, color="FFFFFF", name="Calibri", size=10.5)
        cell.fill = PatternFill("solid", fgColor="0F766E")
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = _BORDURE_EXCEL
    ws.row_dimensions[ligne].height = 22
    if largeurs:
        for i, largeur in enumerate(largeurs, start=1):
            ws.column_dimensions[get_column_letter(i)].width = largeur


_BORDURE_FINE = Side(style="thin", color="D7DEE7")
_BORDURE_EXCEL = Border(left=_BORDURE_FINE, right=_BORDURE_FINE, top=_BORDURE_FINE, bottom=_BORDURE_FINE)
_REMPLISSAGE_ALTERNE = PatternFill("solid", fgColor="F6F9F8")
_REMPLISSAGE_TOTAL = PatternFill("solid", fgColor="D6F0EC")
_FORMAT_DEVISE = f'#,##0.00 "{config.DEVISE}"'
_FORMAT_NOMBRE = "#,##0.00"


def _excel_titre(ws, ligne: int, texte: str, colonnes: int) -> None:
    cell = ws.cell(row=ligne, column=1, value=texte)
    cell.font = Font(bold=True, size=14, color="115E59", name="Calibri")
    ws.merge_cells(start_row=ligne, start_column=1, end_row=ligne, end_column=max(1, colonnes))
    ws.row_dimensions[ligne].height = 24


def _feuille_devis(wb: Workbook, projet: dict[str, Any], devis: dict[str, Any]) -> None:
    ws = wb.active
    ws.title = "Devis"
    ws.sheet_view.showGridLines = False
    infos = projet.get("infos", {})
    totaux = devis["totaux"]

    _excel_titre(ws, 1, f"Devis estimatif — {infos.get('nom', 'Projet')}", 6)
    ws["A2"] = f"Client : {infos.get('client') or '-'}"
    ws["A3"] = f"Référence : {infos.get('reference') or '-'}   |   Date : {_date_fr(infos.get('date'))}   |   Auteur : {infos.get('auteur') or '-'}"
    ws["A2"].font = Font(size=10, color="475569")
    ws["A3"].font = Font(size=10, color="475569")

    ligne_entete = 5
    _excel_entete(
        ws, ligne_entete,
        ["Catégorie", "Désignation", "Unité", "Quantité", "P.U. HT", "Total HT"],
        [20, 62, 10, 12, 16, 18],
    )
    ligne = ligne_entete + 1
    for _, item in devis["df"].iterrows():
        total = float(item["Quantité"]) * float(item["PU HT"])
        valeurs = [item["Catégorie"], item["Désignation"], item["Unité"], float(item["Quantité"]), float(item["PU HT"]), total]
        for col, valeur in enumerate(valeurs, start=1):
            cell = ws.cell(row=ligne, column=col, value=valeur)
            cell.border = _BORDURE_EXCEL
            cell.font = Font(size=10, name="Calibri")
            if ligne % 2 == 0:
                cell.fill = _REMPLISSAGE_ALTERNE
            if col == 4:
                cell.number_format = _FORMAT_NOMBRE
                cell.alignment = Alignment(horizontal="right")
            if col in (5, 6):
                cell.number_format = _FORMAT_DEVISE
                cell.alignment = Alignment(horizontal="right")
        ligne += 1

    ligne += 1
    lignes_totaux = [
        ("Total brut HT", totaux["brut_ht"], False),
        (f"Remise ({totaux['remise_pct']:.1f} %)", -totaux["remise"] if totaux["remise"] else 0.0, False),
        ("Net HT", totaux["net_ht"], True),
        (f"TVA ({totaux['tva_pct']:.1f} %)", totaux["tva"], False),
        ("TOTAL TTC", totaux["ttc"], True),
    ]
    for label, montant, accent in lignes_totaux:
        cell_label = ws.cell(row=ligne, column=5, value=label)
        cell_montant = ws.cell(row=ligne, column=6, value=montant)
        cell_label.font = Font(bold=accent, size=10.5, name="Calibri", color="115E59" if accent else "0F172A")
        cell_montant.font = Font(bold=accent, size=10.5, name="Calibri", color="115E59" if accent else "0F172A")
        cell_montant.number_format = _FORMAT_DEVISE
        cell_label.alignment = Alignment(horizontal="right")
        cell_montant.alignment = Alignment(horizontal="right")
        if accent:
            for c in (cell_label, cell_montant):
                c.fill = _REMPLISSAGE_TOTAL
                c.border = _BORDURE_EXCEL
        if label == "TOTAL TTC":
            for c in (cell_label, cell_montant):
                c.fill = PatternFill("solid", fgColor="0F766E")
                c.font = Font(bold=True, size=11.5, color="FFFFFF", name="Calibri")
        ligne += 1

    ws.cell(row=ligne + 1, column=1, value=(
        "Prix indicatifs à confirmer par devis fournisseurs. Document d'aide au chiffrage à valider par un professionnel."
    )).font = Font(italic=True, size=9, color="64748B")


def _feuille_cables(wb: Workbook, projet: dict[str, Any]) -> None:
    ws = wb.create_sheet("Carnet de câbles")
    ws.sheet_view.showGridLines = False
    headers = [
        "Tableau", "Repère", "Tension", "Application", "Type de câble", "Matériau", "Pose",
        "Longueur (m)", "Puissance (W)", "cos φ", "Temp. (°C)", "Circuits groupés",
        "Ib (A)", "In (A)", "Iz corrigée (A)", "Section (mm²)", "ΔU (%)", "ΔU max (%)",
        "Statut", "Critère déterminant",
    ]
    largeurs = [16, 26, 14, 20, 28, 11, 8, 12, 13, 8, 11, 11, 10, 9, 13, 13, 10, 11, 12, 34]
    _excel_titre(ws, 1, f"Carnet de câbles — {projet.get('infos', {}).get('nom', '')}", len(headers))
    _excel_entete(ws, 3, headers, largeurs)
    ligne = 4
    for cable in projet.get("cables", []):
        e, r = cable["entree"], cable["resultat"]
        valeurs = [
            e.get("tableau"), e.get("repere"), libelle_tension(e.get("tension", "")),
            e.get("application"), e.get("type_cable"), e.get("materiau"), e.get("pose"),
            e.get("longueur_m"), e.get("puissance_w"), e.get("cos_phi"), e.get("temperature_c"),
            e.get("circuits_groupes"), r.get("ib_a"), r.get("in_a"), r.get("iz_corrigee_a"),
            r.get("section_mm2"), r.get("du_pct"), r.get("du_max_pct"),
            "Conforme" if r.get("statut") == STATUT_CONFORME else "À revoir", r.get("critere"),
        ]
        for col, valeur in enumerate(valeurs, start=1):
            cell = ws.cell(row=ligne, column=col, value=valeur)
            cell.border = _BORDURE_EXCEL
            cell.font = Font(size=10, name="Calibri")
            if ligne % 2 == 0:
                cell.fill = _REMPLISSAGE_ALTERNE
            if col in (8, 9, 10, 11, 13, 14, 15, 16, 17, 18):
                cell.alignment = Alignment(horizontal="right")
                cell.number_format = "#,##0.00" if col in (10,) else "#,##0.0"
            if col == 19:
                cell.font = Font(size=10, bold=True, name="Calibri",
                                 color="15803D" if valeur == "Conforme" else "B91C1C")
        ligne += 1
    if projet.get("cables"):
        ws.auto_filter.ref = f"A3:{get_column_letter(len(headers))}{ligne - 1}"
        ws.freeze_panes = "C4"


def _feuille_bilan(wb: Workbook, projet: dict[str, Any]) -> None:
    ws = wb.create_sheet("Bilan de puissance")
    ws.sheet_view.showGridLines = False
    reglages = projet.get("reglages", {})
    ks = float(reglages.get("ks", 0.8))
    cos_phi = float(reglages.get("cos_phi", 0.85))
    tension = reglages.get("tension_generale", "400 V — Triphasé")
    tableaux = projet.get("tableaux", {})
    bilan = bilan_global(tableaux, ks, cos_phi, tension)

    headers = ["Tableau", "Circuit", "Type d'usage", "Qté", "P unitaire (W)", "P installée (W)", "Ku", "P absorbée (W)", "I estimé (A)"]
    largeurs = [16, 34, 22, 8, 15, 15, 8, 15, 13]
    _excel_titre(ws, 1, f"Bilan de puissance — {projet.get('infos', {}).get('nom', '')}", len(headers))
    _excel_entete(ws, 3, headers, largeurs)
    ligne = 4
    for nom, circuits in tableaux.items():
        for c in circuits:
            p_inst = c["quantite"] * c["puissance_w"]
            p_abs = p_inst * c["ku"]
            valeurs = [
                nom, c["nom"], c["type"], c["quantite"], c["puissance_w"], p_inst,
                c["ku"], p_abs, round(courant_estime(p_abs, tension, cos_phi), 2),
            ]
            for col, valeur in enumerate(valeurs, start=1):
                cell = ws.cell(row=ligne, column=col, value=valeur)
                cell.border = _BORDURE_EXCEL
                cell.font = Font(size=10, name="Calibri")
                if ligne % 2 == 0:
                    cell.fill = _REMPLISSAGE_ALTERNE
                if col >= 4:
                    cell.alignment = Alignment(horizontal="right")
                    cell.number_format = "#,##0.00" if col == 7 else "#,##0.0"
            ligne += 1
        r = resume_tableau(circuits)
        ws.cell(row=ligne, column=2, value=f"Sous-total {nom}")
        for col, valeur in ((5, r["p_installee_w"]), (7, r["p_absorbe_w"]), (8, round(courant_estime(r["p_absorbe_w"], tension, cos_phi), 2))):
            ws.cell(row=ligne, column=col, value=valeur)
        for col in range(1, len(headers) + 1):
            cell = ws.cell(row=ligne, column=col)
            cell.fill = _REMPLISSAGE_TOTAL
            cell.font = Font(bold=True, size=10, name="Calibri", color="115E59")
            cell.border = _BORDURE_EXCEL
            if col >= 4:
                cell.number_format = "#,##0.0"
        ligne += 1

    ligne += 1
    _excel_titre(ws, ligne, "Synthèse globale", 4)
    ligne += 1
    synthese = [
        ("Puissance installée totale (W)", bilan["p_installee_w"]),
        ("Puissance absorbée totale (W)", bilan["p_absorbe_w"]),
        ("Coefficient de foisonnement global Ks", ks),
        ("Puissance appelée (W)", bilan["p_appelee_w"]),
        ("Facteur de puissance cos φ", cos_phi),
        ("Puissance apparente (kVA)", bilan["s_kva"]),
        ("Courant de pointe estimé (A)", bilan["i_pointe_a"]),
        ("Calibre de tête suggéré (A)", bilan["calibre_principal_a"] or ""),
    ]
    for label, valeur in synthese:
        ws.cell(row=ligne, column=1, value=label).font = Font(size=10, bold=True, name="Calibri")
        ws.cell(row=ligne, column=1).border = _BORDURE_EXCEL
        cell = ws.cell(row=ligne, column=2, value=valeur)
        cell.font = Font(size=10, name="Calibri")
        cell.border = _BORDURE_EXCEL
        cell.alignment = Alignment(horizontal="right")
        cell.number_format = "#,##0.00" if isinstance(valeur, float) and valeur % 1 else "#,##0"
        ligne += 1
    ws.column_dimensions["A"].width = 34
    ws.column_dimensions["B"].width = 24


def excel_complet(projet: dict[str, Any], devis: dict[str, Any] | None = None) -> bytes:
    """Classeur Excel complet : devis, carnet de câbles et bilan de puissance."""
    devis = devis or construire_devis(projet)
    wb = Workbook()
    _feuille_devis(wb, projet, devis)
    _feuille_cables(wb, projet)
    _feuille_bilan(wb, projet)
    flux = BytesIO()
    wb.save(flux)
    return flux.getvalue()

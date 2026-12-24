"""Genere les logos VoltPlan (assets/logo.png, logo_blanc.png et mark.png)."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

RACINE = Path(__file__).resolve().parent.parent
ASSETS = RACINE / "assets"
ASSETS.mkdir(exist_ok=True)

TEAL_FONCE = (17, 94, 89)
TEAL = (15, 118, 110)
TEAL_CLAIR = (20, 184, 166)
ENCRE = (15, 23, 42)
AMBRE = (251, 191, 36)
BLANC = (255, 255, 255)
TEAL_PALE = (153, 246, 228)

# Sommet de l'eclair dans un repere 200 x 200.
ECLAIR = [(117, 24), (52, 116), (93, 116), (79, 177), (151, 80), (108, 80)]


def _police(taille: int) -> ImageFont.FreeTypeFont:
    candidats = [
        "C:/Windows/Fonts/segoeuib.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
        "C:/Windows/Fonts/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    ]
    for chemin in candidats:
        if Path(chemin).exists():
            return ImageFont.truetype(chemin, taille)
    return ImageFont.load_default(size=taille)


def _degrade(taille: int, c1: tuple[int, int, int], c2: tuple[int, int, int]) -> Image.Image:
    """Degrade diagonal doux entre deux couleurs."""
    masque = Image.linear_gradient("L").rotate(45, expand=True)
    w, h = masque.size
    marge = int(w * 0.25)
    masque = masque.crop((marge, marge, w - marge, h - marge)).resize((taille, taille))
    return Image.composite(Image.new("RGB", (taille, taille), c2), Image.new("RGB", (taille, taille), c1), masque)


def _marque(taille: int, echelle: int = 4) -> Image.Image:
    """Carre arrondi degrade avec l'eclair blanc et une etincelle ambre (RGBA)."""
    t = taille * echelle
    s = t / 200.0
    fond = _degrade(t, TEAL_FONCE, TEAL_CLAIR).convert("RGBA")
    masque = Image.new("L", (t, t), 0)
    ImageDraw.Draw(masque).rounded_rectangle((0, 0, t - 1, t - 1), radius=int(46 * s), fill=255)
    marque = Image.new("RGBA", (t, t), (0, 0, 0, 0))
    marque.paste(fond, (0, 0), masque)

    dessin = ImageDraw.Draw(marque)
    # Ombre douce de l'eclair.
    ombre = [(x * s + 2.5 * s, y * s + 3.5 * s) for x, y in ECLAIR]
    dessin.polygon(ombre, fill=(9, 62, 60, 90))
    dessin.polygon([(x * s, y * s) for x, y in ECLAIR], fill=BLANC + (255,))
    # Etincelle ambre.
    cx, cy, r = 152 * s, 44 * s, 11 * s
    dessin.ellipse((cx - r, cy - r, cx + r, cy + r), fill=AMBRE + (255,))
    return marque.resize((taille, taille), Image.LANCZOS)


def _logo_horizontal(fond: tuple[int, int, int], couleur_volt: tuple[int, int, int],
                     couleur_plan: tuple[int, int, int], nom: str, marge: int = 8) -> None:
    hauteur = 240
    marque = _marque(hauteur - 2 * marge)
    police = _police(132)
    texte1, texte2 = "Volt", "Plan"
    largeur1 = int(ImageDraw.Draw(Image.new("RGB", (1, 1))).textlength(texte1, font=police))
    largeur2 = int(ImageDraw.Draw(Image.new("RGB", (1, 1))).textlength(texte2, font=police))
    largeur = marge + marque.width + 26 + largeur1 + largeur2 + marge + 10
    image = Image.new("RGB", (largeur, hauteur), fond)
    image.paste(marque, (marge, marge), marque)
    dessin = ImageDraw.Draw(image)
    x = marge + marque.width + 24
    # Centrage vertical optique du texte.
    boite = dessin.textbbox((0, 0), texte1, font=police)
    y = (hauteur - (boite[3] - boite[1])) / 2 - boite[1]
    dessin.text((x, y), texte1, font=police, fill=couleur_volt)
    dessin.text((x + largeur1 - 2, y), texte2, font=police, fill=couleur_plan)
    image.save(ASSETS / nom, "PNG", optimize=True)


def main() -> None:
    _logo_horizontal(BLANC, ENCRE, TEAL, "logo.png")
    _logo_horizontal(TEAL_FONCE, BLANC, TEAL_PALE, "logo_blanc.png")
    _marque(256, echelle=2).save(ASSETS / "mark.png", "PNG")
    print("Logos generes dans", ASSETS)


if __name__ == "__main__":
    main()

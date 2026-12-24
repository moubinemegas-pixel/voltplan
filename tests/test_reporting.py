"""Tests des exports PDF et Excel."""

from __future__ import annotations

from io import BytesIO

import pytest
from openpyxl import load_workbook

from core.demo import exemple_projet
from core.quote import construire_devis
from core.reporting import (
    devis_pdf,
    excel_complet,
    rapport_bilan_pdf,
    rapport_cables_pdf,
    rapport_complet_pdf,
    sanitize,
)
from core.storage import nouveau_projet


@pytest.fixture(scope="module")
def projet_exemple():
    return exemple_projet()


def test_sanitize_convertit_les_caracteres_non_latin1():
    texte = sanitize("ΔU ≥ 3 % — φ × √3 • 25 °C’œuvre €")
    texte.encode("latin-1")  # ne doit pas lever
    assert "≥" not in texte and "—" not in texte and "Δ" not in texte
    assert sanitize(None) == ""
    assert sanitize("Texte simple") == "Texte simple"


def test_pdf_commencent_par_entete_pdf(projet_exemple):
    for fonction in (rapport_cables_pdf, rapport_bilan_pdf):
        data = fonction(projet_exemple)
        assert data[:5] == b"%PDF-"
        assert len(data) > 10_000


def test_devis_et_rapport_complet(projet_exemple):
    devis = construire_devis(projet_exemple)
    for fonction in (devis_pdf, rapport_complet_pdf):
        data = fonction(projet_exemple, devis)
        assert data[:5] == b"%PDF-"
        assert len(data) > 20_000


def test_pdf_projet_vide():
    projet = nouveau_projet()
    for fonction in (rapport_cables_pdf, rapport_bilan_pdf, devis_pdf, rapport_complet_pdf):
        data = fonction(projet)
        assert data[:5] == b"%PDF-"
        assert len(data) > 1_000


def test_devis_pdf_sans_argument_devis(projet_exemple):
    data = devis_pdf(projet_exemple)
    assert data[:5] == b"%PDF-"


def test_excel_complet(projet_exemple):
    devis = construire_devis(projet_exemple)
    data = excel_complet(projet_exemple, devis)
    assert data[:2] == b"PK"
    wb = load_workbook(BytesIO(data))
    assert len(wb.sheetnames) == 3
    # Le classeur contient le devis, les câbles et le bilan
    texte = " ".join(
        str(cellule.value)
        for feuille in wb.worksheets
        for ligne in feuille.iter_rows()
        for cellule in ligne
        if cellule.value is not None
    )
    assert "Résidence Les Oliviers" in texte
    assert "Tot" in texte or "TOTAL" in texte or "Total" in texte


def test_excel_projet_vide():
    data = excel_complet(nouveau_projet())
    assert data[:2] == b"PK"
    wb = load_workbook(BytesIO(data))
    assert len(wb.sheetnames) == 3

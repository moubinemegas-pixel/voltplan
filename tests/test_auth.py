"""Tests de l'authentification (PBKDF2-SHA256, secrets, mode démonstration)."""

from __future__ import annotations

import pytest

from core import config
from core.auth import (
    ALGORITHME,
    authentifier,
    charger_utilisateurs,
    hacher_mot_de_passe,
    verifier_mot_de_passe,
)


class TestHachage:
    def test_format_de_l_empreinte(self):
        empreinte = hacher_mot_de_passe("Secret-2026!", iterations=1000)
        parties = empreinte.split("$")
        assert len(parties) == 4
        assert parties[0] == ALGORITHME
        assert parties[1] == "1000"
        assert len(parties[2]) == 32  # sel de 16 octets en hexadécimal
        assert len(parties[3]) == 64  # SHA-256 en hexadécimal

    def test_sel_aleatoire(self):
        assert hacher_mot_de_passe("abc", iterations=1000) != hacher_mot_de_passe("abc", iterations=1000)

    def test_verification(self):
        empreinte = hacher_mot_de_passe("MotDePasse#1", iterations=2000)
        assert verifier_mot_de_passe("MotDePasse#1", empreinte) is True
        assert verifier_mot_de_passe("MotDePasse#2", empreinte) is False
        assert verifier_mot_de_passe("", empreinte) is False
        assert verifier_mot_de_passe("MotDePasse#1", "n'importe quoi") is False
        assert verifier_mot_de_passe("x", "pbkdf2_sha256$abc$zz$yy") is False
        assert verifier_mot_de_passe("x", "") is False

    def test_sel_deterministe(self):
        a = hacher_mot_de_passe("abc", sel=b"0" * 16, iterations=500)
        b = hacher_mot_de_passe("abc", sel=b"0" * 16, iterations=500)
        assert a == b

    def test_compatibilite_mot_de_passe_en_clair(self):
        assert verifier_mot_de_passe("secret", "secret") is True
        assert verifier_mot_de_passe("autre", "secret") is False


class TestChargementUtilisateurs:
    def test_mode_demonstration_par_defaut(self):
        utilisateurs, demo = charger_utilisateurs(None, None)
        assert demo is True
        assert list(utilisateurs.keys()) == [config.DEMO_USER]
        assert authentifier(config.DEMO_USER, config.DEMO_PASSWORD, utilisateurs) is True
        assert authentifier(config.DEMO_USER, "mauvais", utilisateurs) is False

    def test_secrets_prioritaires(self):
        empreinte = hacher_mot_de_passe("TopSecret!", iterations=1000)
        secrets = {"auth": {"users": {"alice": empreinte, "bob": {"password_hash": empreinte}}}}
        # La structure attendue par l'application est directement le bloc [auth]
        utilisateurs, demo = charger_utilisateurs(secrets["auth"], "env:user")
        assert demo is False
        assert set(utilisateurs) == {"alice", "bob"}
        assert authentifier("alice", "TopSecret!", utilisateurs) is True
        assert authentifier("bob", "TopSecret!", utilisateurs) is True

    def test_variable_environnement(self):
        empreinte = hacher_mot_de_passe("EnvPass", iterations=1000)
        utilisateurs, demo = charger_utilisateurs(None, f"charlie:{empreinte}, dora : {empreinte}")
        assert demo is False
        assert set(utilisateurs) == {"charlie", "dora"}
        assert authentifier("dora", "EnvPass", utilisateurs) is True

    def test_utilisateur_inconnu(self):
        utilisateurs, _ = charger_utilisateurs(None, "charlie:abc")
        assert authentifier("inconnu", "abc", utilisateurs) is False
        assert authentifier("", "abc", utilisateurs) is False
        assert authentifier("  ", "", utilisateurs) is False

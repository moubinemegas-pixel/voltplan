"""Authentification : mots de passe haches (PBKDF2-SHA256) ou compte de demonstration."""

from __future__ import annotations

import hashlib
import hmac
import secrets as _secrets
from functools import lru_cache
from typing import Any, Mapping

from . import config

ALGORITHME = "pbkdf2_sha256"
ITERATIONS = 260_000


def hacher_mot_de_passe(
    mot_de_passe: str,
    *,
    sel: bytes | None = None,
    iterations: int = ITERATIONS,
) -> str:
    """Retourne une empreinte au format 'pbkdf2_sha256$iterations$sel$hash'."""
    sel = sel or _secrets.token_bytes(16)
    derive = hashlib.pbkdf2_hmac("sha256", mot_de_passe.encode("utf-8"), sel, iterations)
    return f"{ALGORITHME}${iterations}${sel.hex()}${derive.hex()}"


def verifier_mot_de_passe(mot_de_passe: str, stocke: str) -> bool:
    """Verifie un mot de passe face a une empreinte PBKDF2 (ou, a defaut, en clair)."""
    if not isinstance(stocke, str) or not stocke:
        return False
    stocke = stocke.strip()
    if stocke.startswith(f"{ALGORITHME}$"):
        try:
            _, iters, sel_hex, hash_hex = stocke.split("$", 3)
            derive = hashlib.pbkdf2_hmac(
                "sha256",
                mot_de_passe.encode("utf-8"),
                bytes.fromhex(sel_hex),
                int(iters),
            )
            return hmac.compare_digest(derive.hex(), hash_hex)
        except (ValueError, TypeError):
            return False
    # Compatibilite : mot de passe en clair dans les secrets (deconseille).
    return hmac.compare_digest(mot_de_passe.encode("utf-8"), stocke.encode("utf-8"))


@lru_cache(maxsize=1)
def _demonstration() -> dict[str, str]:
    sel = b"voltplan-demonstration"
    return {
        config.DEMO_USER: hacher_mot_de_passe(config.DEMO_PASSWORD, sel=sel, iterations=120_000)
    }


def charger_utilisateurs(
    secrets_auth: Mapping[str, Any] | None = None,
    env_value: str | None = None,
) -> tuple[dict[str, str], bool]:
    """Construit le dictionnaire {utilisateur: empreinte}.

    Priorite : secrets de l'application, puis variable d'environnement
    VOLTPLAN_USERS ("user:hash,user2:hash"), puis compte de demonstration.
    Retourne (utilisateurs, mode_demonstration).
    """
    utilisateurs: dict[str, str] = {}

    if secrets_auth:
        source = secrets_auth.get("users") if "users" in secrets_auth else secrets_auth
        if isinstance(source, Mapping):
            for nom, valeur in source.items():
                if isinstance(valeur, str):
                    utilisateurs[str(nom)] = valeur
                elif isinstance(valeur, Mapping) and isinstance(valeur.get("password_hash"), str):
                    utilisateurs[str(nom)] = valeur["password_hash"]

    if not utilisateurs and env_value:
        for morceau in env_value.split(","):
            if ":" in morceau:
                nom, empreinte = morceau.split(":", 1)
                if nom.strip() and empreinte.strip():
                    utilisateurs[nom.strip()] = empreinte.strip()

    if not utilisateurs:
        return dict(_demonstration()), True
    return utilisateurs, False


def authentifier(utilisateur: str, mot_de_passe: str, utilisateurs: Mapping[str, str]) -> bool:
    """Verifie les identifiants d'un utilisateur."""
    nom = (utilisateur or "").strip()
    if not nom or nom not in utilisateurs:
        # Comparaison factice pour conserver un temps de reponse constant.
        verifier_mot_de_passe(mot_de_passe or "", hacher_mot_de_passe("factice", sel=b"0" * 16, iterations=1000))
        return False
    return verifier_mot_de_passe(mot_de_passe or "", utilisateurs[nom])

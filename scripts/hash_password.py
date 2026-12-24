"""Genere une empreinte PBKDF2-SHA256 pour un mot de passe.

Usage :
    python scripts/hash_password.py "mon_mot_de_passe"
    python scripts/hash_password.py            # saisie masquee

Copiez ensuite la ligne [auth] affichee dans .streamlit/secrets.toml.
"""

from __future__ import annotations

import getpass
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))

from core.auth import hacher_mot_de_passe  # noqa: E402


def main() -> None:
    if len(sys.argv) > 1:
        mot_de_passe = sys.argv[1]
    else:
        mot_de_passe = getpass.getpass("Mot de passe a hacher : ")
        confirmation = getpass.getpass("Confirmer le mot de passe : ")
        if mot_de_passe != confirmation:
            print("Les deux saisies sont differentes.")
            sys.exit(1)
    if not mot_de_passe:
        print("Mot de passe vide refuse.")
        sys.exit(1)
    empreinte = hacher_mot_de_passe(mot_de_passe)
    print()
    print("Empreinte generee :")
    print(empreinte)
    print()
    print("A placer dans .streamlit/secrets.toml (ou dans la variable d'environnement VOLTPLAN_USERS) :")
    print()
    print("[auth]")
    print(f'users = {{ "admin" = "{empreinte}" }}')
    print()
    print('Variable d\'environnement : VOLTPLAN_USERS="admin:' + empreinte + '"')


if __name__ == "__main__":
    main()

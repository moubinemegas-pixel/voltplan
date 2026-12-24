"""Guide & hypothèses : démarche, formules, tables de référence et limites de l'outil."""

from __future__ import annotations

import streamlit as st

from core import config, ui
from core.cable import (
    CALIBRES_A,
    K_ADIABATIQUE,
    K_GROUPEMENT,
    K_MATERIAU,
    K_MONO,
    K_TEMP,
    POSES,
    SECTIONS_MM2,
)


def _table(headers: list[str], rows: list[list[str]], col_num: set[int] | None = None) -> str:
    col_num = col_num or set()
    entetes = "".join(
        f'<th class="{"num" if i in col_num else ""}">{ui.esc(h)}</th>' for i, h in enumerate(headers)
    )
    corps = "".join(
        "<tr>" + "".join(
            f'<td class="{"num" if i in col_num else ""}">{ui.esc(cellule)}</td>' for i, cellule in enumerate(row)
        ) + "</tr>"
        for row in rows
    )
    return f'<div class="vp-table-wrap"><table class="vp-table"><thead><tr>{entetes}</tr></thead><tbody>{corps}</tbody></table></div>'


def afficher() -> None:
    ui.page_entete(
        "Guide & hypothèses",
        "Méthode de dimensionnement, formules, tables de référence et limites d'utilisation de VoltPlan",
        "◎",
        ui.pastille(f"Version {config.APP_VERSION}", "teal"),
    )

    # --- Démarche ------------------------------------------------------------
    with st.container(border=True):
        ui.titre_carte("Démarche de dimensionnement", "Cinq étapes pour passer d'un besoin à un dossier chiffré.", "◈")
        etapes = [
            ("Éclairage", "Éclairage", "1. Cadrer le projet", "Renseignez le client, la référence, l'auteur et la TVA dans le tableau de bord."),
            ("", "◈", "2. Dimensionner les départs", "Pour chaque départ : puissance, tension, cos φ, longueur, mode de pose et application. VoltPlan retient la plus petite section qui satisfait courant admissible, chute de tension et court-circuit."),
            ("", "▤", "3. Construire le bilan de puissance", "Créez vos tableaux (TGBT, divisionnaires…), listez les circuits avec leur Ku, puis réglez Ks, cos φ et tension générale pour obtenir la puissance appelée et le calibre de tête."),
            ("", "▦", "4. Chiffrer", "La nomenclature se génère automatiquement (câbles, disjoncteurs) : ajustez quantités et prix, ajoutez vos lignes libres, remise et TVA."),
            ("", "⬇", "5. Exporter", "Éditez les notes de calcul PDF, le devis, le dossier technique complet et le classeur Excel, ou sauvegardez le projet en JSON pour le reprendre plus tard."),
        ]
        # Le premier libelle de la premiere etape est nettoye (pas d'icone utile ici).
        etapes[0] = ("", "◈", etapes[0][2], etapes[0][3])
        html_etapes = "".join(
            f'<div class="vp-etape"><div class="vp-etape-num">{i}</div><div class="vp-etape-corps">'
            f'<div class="vp-etape-titre">{ui.esc(titre)}</div>'
            f'<div class="vp-etape-texte">{ui.esc(texte)}</div></div></div>'
            for i, (_, _, titre, texte) in enumerate(etapes, start=1)
        )
        st.markdown(f'<div class="vp-etapes">{html_etapes}</div>', unsafe_allow_html=True)

    # --- Formules ------------------------------------------------------------
    with st.container(border=True):
        ui.titre_carte("Formules utilisées", "Relations de base appliquées pour chaque départ.", "∑")
        formules = [
            ("Courant d'emploi", "Ib = P / (U × cos φ)   [monophasé]\nIb = P / (√3 × U × cos φ)   [triphasé]",
             "P : puissance active en W ; U : tension entre phase et neutre (230 V) ou entre phases (400 V)."),
            ("Chute de tension", "ΔU = b × L × Ib × (ρ × cos φ / S + λ × sin φ)\nΔU % = ΔU / U × 100",
             "b = 2 en monophasé, b = √3 en triphasé ; L : longueur en m ; S : section en mm² ; ρ(Cu) = 0,0225 et ρ(Al) = 0,036 Ω·mm²/m ; λ = 0,08 mΩ/m."),
            ("Courant admissible corrigé", "Iz = Iz_table × k_temp × k_groupement × k_matériau × k_mono\nCondition : Iz ≥ In",
             "k_mono = 1,15 pour 2 conducteurs chargés (majoration accordée au régime monophasé) ; k_matériau = 0,78 pour l'aluminium."),
            ("Contrainte adiabatique", "S ≥ Icc × √t / k",
             "k = 115 (Cu/PVC), 143 (Cu/PR), 76 (Al/PVC), 94 (Al/PR) ; t : durée de coupure en s ; Icc : courant de court-circuit présumé en A."),
            ("Bilan de puissance", "P_absorbée = Σ (quantité × P_unitaire × Ku)\nP_appelée = Ks × Σ P_absorbée\nS = P_appelée / cos φ",
             "Ku : coefficient d'utilisation par usage ; Ks : simultanéité globale ; I_pointe = P_appelée / (√3 × U × cos φ) en triphasé, ou P_appelée / (U × cos φ) en monophasé."),
            ("Compensation réactive", "Qc = P × (tan φ_initial − tan φ_visé)",
             "La puissance réactive à installer est arrondie au module de condensateurs standard immédiatement supérieur."),
        ]
        st.markdown(
            '<div class="vp-formules">'
            + "".join(
                f'<div class="vp-formule"><b>{ui.esc(titre)}</b><code>{ui.esc(formule)}</code><span>{ui.esc(note)}</span></div>'
                for titre, formule, note in formules
            )
            + "</div>",
            unsafe_allow_html=True,
        )

    # --- Tables de reference -------------------------------------------------
    with st.container(border=True):
        ui.titre_carte("Coefficients de correction", "Température ambiante et groupement de circuits.", "▤")
        colonne_gauche, colonne_droite = st.columns(2, gap="large")

        with colonne_gauche:
            st.markdown("**Facteur de température k_temp**")
            temperatures = sorted(K_TEMP["PVC"].keys())
            st.markdown(
                _table(
                    ["Température (°C)"] + [f"{t} °C" for t in temperatures],
                    [
                        ["PVC (70 °C)"] + [ui.fr_num(K_TEMP["PVC"][t], 2) for t in temperatures],
                        ["PR / XLPE (90 °C)"] + [ui.fr_num(K_TEMP["PR"][t], 2) for t in temperatures],
                    ],
                    col_num=set(range(1, len(temperatures) + 1)),
                ),
                unsafe_allow_html=True,
            )

        with colonne_droite:
            st.markdown("**Facteur de groupement k_groupement**")
            groupes = sorted(K_GROUPEMENT.keys())
            st.markdown(
                _table(
                    ["Nombre de circuits"] + [str(g) for g in groupes],
                    [["Coefficient"] + [ui.fr_num(K_GROUPEMENT[g], 2) for g in groupes]],
                    col_num=set(range(1, len(groupes) + 1)),
                ),
                unsafe_allow_html=True,
            )
            st.markdown(
                f'<div class="vp-note" style="margin-top:.5rem">Pour un nombre de circuits intermédiaire, '
                "le facteur du palier inférieur est retenu (hypothèse sécuritaire). "
                f"k_matériau : {ui.fr_num(K_MATERIAU['Cuivre'], 2)} (cuivre), {ui.fr_num(K_MATERIAU['Aluminium'], 2)} (aluminium) ; "
                f"k_mono = {ui.fr_num(K_MONO, 2)} ; k_adiabatique : "
                + ", ".join(
                    f"{m}/{i} = {ui.fr_num(K_ADIABATIQUE[m][i], 0)}" for m in ("Cuivre", "Aluminium") for i in ("PVC", "PR")
                )
                + ".</div>",
                unsafe_allow_html=True,
            )

    with st.container(border=True):
        ui.titre_carte(
            "Courants admissibles Iz de référence (A)",
            "Conducteurs cuivre, 3 conducteurs chargés, température ambiante de 30 °C, avant facteurs de correction.",
            "▤",
        )
        lignes = []
        for section in SECTIONS_MM2:
            ligne = [f"{ui.fr_num(section, 1) if section != int(section) else ui.fr_num(section, 0)} mm²"]
            for code in ("A", "B", "C", "D", "E"):
                ligne.append(ui.fr_num(POSES[code]["iz"][section], 1))
            lignes.append(ligne)
        st.markdown(
            _table(["Section", "A — Encastré", "B — Conduit", "C — Fixé mur", "D — Enterré", "E — Air libre"], lignes, col_num={0, 1, 2, 3, 4, 5}),
            unsafe_allow_html=True,
        )
        st.markdown(
            '<div class="vp-note" style="margin-top:.5rem">Modes de pose : <b>A</b> ' + ui.esc(POSES["A"]["label"].split(" — ", 1)[1] + " ; ")
            + "<b>B</b> " + ui.esc(POSES["B"]["label"].split(" — ", 1)[1] + " ; ")
            + "<b>C</b> " + ui.esc(POSES["C"]["label"].split(" — ", 1)[1] + " ; ")
            + "<b>D</b> " + ui.esc(POSES["D"]["label"].split(" — ", 1)[1] + " ; ")
            + "<b>E</b> " + ui.esc(POSES["E"]["label"].split(" — ", 1)[1])
            + ". Valeurs indicatives de travail : pour un projet d'exécution, se référer aux tableaux officiels de la norme et aux notices des fabricants.</div>",
            unsafe_allow_html=True,
        )

    # --- Calibres, sections, seuils -----------------------------------------
    colonne_gauche, colonne_droite = st.columns(2, gap="large")
    with colonne_gauche:
        with st.container(border=True):
            ui.titre_carte("Calibres et sections normalisés", "Valeurs retenues par le moteur de calcul.", "≡")
            st.markdown("**Calibres de protection (A)**")
            st.markdown(
                '<div class="vp-chips">' + "".join(f'<span class="vp-chip">{ui.fr_num(c, 0)} A</span>' for c in CALIBRES_A) + "</div>",
                unsafe_allow_html=True,
            )
            st.markdown('<div style="height:.6rem"></div>', unsafe_allow_html=True)
            st.markdown("**Sections normalisées (mm²)**")
            st.markdown(
                '<div class="vp-chips">' + "".join(f'<span class="vp-chip">{ui.fr_num(s, 1) if s != int(s) else ui.fr_num(s, 0)}</span>' for s in SECTIONS_MM2) + "</div>",
                unsafe_allow_html=True,
            )

    with colonne_droite:
        with st.container(border=True):
            ui.titre_carte("Chutes de tension maximales et sections minimales", "Seuils appliqués selon l'application du départ.", "◎")
            from core.cable import APPLICATIONS

            st.markdown(
                _table(
                    ["Application", "ΔU max (%)", "Section min. (mm²)"],
                    [
                        [app, ui.fr_num(val["du_max"], 1), ui.fr_num(val["s_min"], 1)]
                        for app, val in APPLICATIONS.items()
                    ],
                    col_num={1, 2},
                ),
                unsafe_allow_html=True,
            )
            st.markdown(
                '<div class="vp-note" style="margin-top:.5rem">Les seuils de chute de tension sont ceux couramment admis '
                "pour les installations alimentées par le réseau public basse tension (NF C 15-100, annexe G) : "
                "3 % pour l'éclairage, 5 % pour les autres usages, 2 % pour une liaison entre tableaux.</div>",
                unsafe_allow_html=True,
            )

    # --- Limites et avertissement -------------------------------------------
    with st.container(border=True):
        ui.titre_carte("Limites de l'outil et avertissement", "À lire avant toute utilisation pour un projet réel.", "⚠")
        gauche, droite = st.columns(2, gap="large")
        with gauche:
            st.markdown(
                '<div class="vp-encart"><b>Hypothèses simplificatrices</b>'
                '<ul class="vp-liste">'
                "<li>Régime permanent établi, charges linéaires, pas de calcul de sélectivité ni de courbes de déclenchement.</li>"
                "<li>Chute de tension évaluée en régime normal à partir de la puissance d'emploi ; les pointes de démarrage des moteurs ne sont pas simulées.</li>"
                "<li>Vérification adiabatique limitée à un courant de court-circuit présumé saisi par l'utilisateur.</li>"
                "<li>Ne traite ni les schémas de liaison à la terre, ni les locaux à risques particuliers, ni la protection foudre.</li>"
                "<li>Les prix sont des ordres de grandeur indicatifs, hors pose, à adapter à chaque marché.</li>"
                "</ul></div>",
                unsafe_allow_html=True,
            )
        with droite:
            st.markdown(
                '<div class="vp-encart vp-encart-amber"><b>Avertissement</b>'
                '<ul class="vp-liste">'
                "<li>VoltPlan est un outil d'aide à la conception et au pré-chiffrage : il ne remplace ni une note de calcul "
                "détaillée, ni la vérification d'un bureau d'études, ni le contrôle d'un organisme agréé.</li>"
                "<li>Les tableaux de courant admissible sont des valeurs de travail inspirées de la NF C 15-100 ; "
                "vérifiez-les systématiquement dans le texte officiel en vigueur et selon les conditions réelles de pose.</li>"
                "<li>Avant toute mise sous tension, faites valider l'installation par un professionnel qualifié.</li>"
                "<li>Les données du projet restent dans votre session de navigateur ; pensez à exporter régulièrement "
                "le fichier JSON pour conserver votre travail.</li>"
                "</ul></div>",
                unsafe_allow_html=True,
            )

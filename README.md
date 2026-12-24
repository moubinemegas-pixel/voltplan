# VoltPlan — Dimensionnement électrique & chiffrage

Application **Streamlit** autonome pour les études d'électricité bâtiment : carnet de câbles
NF C 15-100, bilan de puissance multi-tableaux, nomenclature et devis estimatif, notes de calcul
PDF et classeur Excel. Marque, interface et code propres à ce projet (aucun élément repris
d'une application tierce).

> Outil d'aide à la conception et au pré-chiffrage : les résultats doivent être vérifiés par un
> professionnel qualifié avant toute mise en œuvre.

---

## 1. Fonctionnalités

| Module | Contenu |
| --- | --- |
| **Connexion** | Authentification par mot de passe haché (PBKDF2-SHA256), compte de démonstration si aucun utilisateur n'est configuré. |
| **Tableau de bord** | Indicateurs clés (départs, puissances, budget), informations du projet, avancement de l'étude, répartition par tableau et par usage, exports du dossier complet. |
| **Carnet de câbles** | Dimensionnement en direct d'un départ : courant d'emploi, calibre de protection, section admissible (facteurs température, groupement, matériau, monophasé), chute de tension, vérification adiabatique, section minimale d'usage. Registre des départs, suppression, export PDF. |
| **Bilan de puissance** | Plusieurs tableaux (TGBT, TD…), circuits par usage avec coefficient Ku, foisonnement global Ks et cos φ, puissance appelée / apparente / courant de pointe, calibre de tête, répartition par tableau et par usage. |
| **Nomenclature & devis** | Génération automatique des lignes (câbles au mètre, disjoncteurs) à partir du carnet et du bilan, quantités et prix unitaires éditables, lignes libres (main d'œuvre, transport…), remise et TVA, récapitulatif, exports PDF et Excel. |
| **Outils** | Compensation réactive (condensateurs), borne de recharge IRVE (chute de tension, section, protection, rappels NF C 15-100-7-722), convertisseur de puissances / courants. Ajout direct au carnet de câbles. |
| **Guide & hypothèses** | Démarche, formules, tables de coefficients (température, groupement, facteurs matériau/monophasé), courants admissibles de référence, calibres, sections, seuils de chute de tension, limites de l'outil. |
| **Projet** | Sauvegarde / import au format JSON, création d'un projet vierge, projet d'exemple « Résidence Les Oliviers » (3 tableaux, 15 circuits, 8 départs). |

Livrables générés :

- **PDF** : note de calcul du carnet de câbles, bilan de puissance, devis, dossier technique complet
  (page de garde, carnet, bilan, devis, notes méthodologiques).
- **Excel (.xlsx)** : classeur complet (devis, carnet de câbles, bilan, informations projet).

---

## 2. Démarrage rapide

Prérequis : **Python 3.11 ou 3.12** (testé avec 3.12.4).

```powershell
cd D:\projet\voltplan
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

L'application s'ouvre sur `http://localhost:8501` (ou le port indiqué par Streamlit).
Pour choisir le port : `... -m streamlit run app.py --server.port 8502`.

### Connexion de démonstration

Tant qu'aucun utilisateur n'est configuré, l'application démarre en **mode démonstration** :

| Identifiant | Mot de passe |
| --- | --- |
| `demo` | `voltplan2026` |

L'écran de connexion rappelle ces identifiants dans ce mode. Le bandeau latéral indique
« Compte de démonstration ».

---

## 3. Authentification en production

Pour désactiver le compte de démonstration et définir vos propres utilisateurs :

1. Générez une empreinte de mot de passe :

   ```powershell
   .\.venv\Scripts\python.exe scripts\hash_password.py "mon_mot_de_passe"
   ```

2. Copiez le bloc `[auth]` affiché dans `.streamlit/secrets.toml`
   (modèle fourni : `.streamlit/secrets.toml.example`, fichier ignoré par Git) :

   ```toml
   [auth]
   users = { "admin" = "pbkdf2_sha256$260000$<sel>$<empreinte>" }
   ```

3. Relancez l'application : le compte de démonstration est automatiquement désactivé.

Variante sans fichier de secrets : variable d'environnement
`VOLTPLAN_USERS="admin:pbkdf2_sha256$260000$<sel>$<empreinte>,autre:<empreinte>"`.

Priorité : `[auth] users` des secrets → variable `VOLTPLAN_USERS` → compte de démonstration.

---

## 4. Prise en main

1. Connectez-vous, puis cliquez sur **Charger un projet d'exemple** (ou **Ouvrir le carnet de câbles**
   pour partir d'une page blanche).
2. **Carnet de câbles** : saisissez un départ (tableau, repère, tension, application, puissance,
   cos φ, longueur, conducteur, type de câble, mode de pose). Le résultat et le détail du calcul
   se mettent à jour en direct ; renseignez un repère pour l'enregistrer dans le registre.
3. **Bilan de puissance** : créez vos tableaux puis ajoutez des circuits (usage, quantité, puissance
   unitaire, Ku). L'onglet **Synthèse globale** calcule Ks, la puissance appelée, le courant de pointe
   et le calibre de tête.
4. **Nomenclature & devis** : les lignes se génèrent seules. Modifiez quantités et prix unitaires,
   ajoutez des lignes libres, réglez remise et TVA ; exportez en PDF ou Excel.
5. **Outils** : dimensionnez un condensateur, une borne IRVE ou convertissez des puissances.
6. **Sauvegardez le projet (.json)** dans la barre latérale pour le reprendre plus tard
   (**Importer un projet JSON**). Un projet importé est normalisé et protégé contre les valeurs
   incohérentes.

---

## 5. Méthode de calcul et hypothèses

Toutes les formules et tables sont également consultables dans l'onglet **Guide & hypothèses**
de l'application.

### 5.1 Carnet de câbles (`core/cable.py`)

- Courant d'emploi : `Ib = P / (U × cos φ)` en monophasé, `Ib = P / (√3 × U × cos φ)` en triphasé.
- Section retenue : la plus petite section normalisée (1,5 → 300 mm², cuivre ou aluminium avec
  coefficient 0,78 pour l'aluminium) satisfaisant **simultanément** :
  - courant admissible corrigé `Iz = Iz_table × k_temp × k_groupement × k_materiau × k_mono ≥ In` ;
  - chute de tension `ΔU` (≤ seuil de l'application) ;
  - section minimale d'usage (éclairage, prises, force motrice, IRVE 10 mm², alimentation de tableau…) ;
  - vérification adiabatique `S ≥ Icc × √t / k` lorsque `Icc` et la durée de coupure sont renseignés.
- Calibre de protection : premier calibre normalisé `≥ Ib` ; la section retenue garantit
  `Iz corrigé ≥ In`.
- Chute de tension : monophasé `ΔU = 2 × ρ × L × Ib / S` ; triphasé `ΔU = √3 × ρ × L × Ib / S`,
  avec ρ(Cu) = 0,0225 Ω·mm²/m et ρ(Al) = 0,036 Ω·mm²/m.
- Facteurs de correction : température ambiante (PVC 70 °C / PR-XLPE 90 °C), groupement de circuits,
  majoration monophasé (1,15) et matériau.
- Courant de court-circuit présumé non renseigné → vérification adiabatique signalée « non vérifiée »
  plutôt que bloquante ; durée de coupure par défaut 0,2 s.

### 5.2 Bilan de puissance (`core/load.py`)

- Par circuit : `P absorbée = quantité × P unitaire × Ku` (Ku proposé par usage, ajustable).
- Global : `P appelée = Ks × Σ P absorbée` ; `S = P appelée / cos φ` ; `I pointe = P appelée / (√3 × U × cos φ)`
  (ou `P appelée / (U × cos φ)` en monophasé).
- Calibre de tête : premier calibre normalisé ≥ courant de pointe, comparé à la puissance installée.
- Chaque tableau dispose de son propre bilan (puissance installée, absorbée, part, courant estimé).

### 5.3 Devis (`core/quote.py`, `core/pricing.py`)

- Lignes automatiques : câbles (quantité = longueur saisie de chaque départ) et disjoncteurs
  (carnet et bilan), regroupés par désignation, à partir d'un barème de prix **indicatifs en XOF**
  (`core/pricing.py`), volontairement simples à ajuster dans l'interface.
- Les modifications manuelles de quantité et de prix sont conservées et réappliquées quand le projet
  évolue (bouton **Réinitialiser les quantités et prix** pour revenir aux valeurs calculées).
- Totaux : brut HT → remise (%) → net HT → TVA (%) → TTC. Devise et taux par défaut configurables.

### 5.4 Outils (`core/tools.py`)

- **Compensation réactive** : `Qc = P × (tan φ initial − tan φ visé)`, arrondi au module standard
  de condensateurs immédiatement supérieur ; courant avant / après et réduction du courant appelé.
- **Bornes IRVE** : dimensionnement de la ligne dédiée selon les puissances de borne courantes
  (3,7 / 7,4 / 11 / 22 kW), longueur, conducteur, mode de pose, circuit groupé ; section minimale
  10 mm² (cuivre) et chute de tension limitée à 5 % ; rappels normatifs NF C 15-100-7-722.
- **Convertisseur** : puissance → courant (I, S, Q selon tension et cos φ), CV → kW, BTU/h → W,
  kcal/h → W, AWG / kcmil → mm² avec table de correspondance.

---

## 6. Exports

| Export | Où | Contenu |
| --- | --- | --- |
| Note de calcul PDF | Carnet de câbles / Tableau de bord | Hypothèses, détail par départ, contrôle de conformité. |
| Bilan de puissance PDF | Bilan de puissance | Synthèse, tableaux, circuits, paramètres. |
| Devis PDF | Nomenclature & devis | En-tête projet, lignes, totaux HT / remise / TVA / TTC. |
| Dossier technique complet PDF | Tableau de bord | Page de garde, note carnet, bilan, devis, notes méthodologiques. |
| Classeur Excel (.xlsx) | Devis / Tableau de bord | Feuilles Devis, Carnet de câbles, Bilan, Informations. |
| Projet JSON | Barre latérale | Projet complet (infos, câbles, tableaux, réglages, devis). |

---

## 7. Tests

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

**109 tests** couvrent : dimensionnement des câbles (mono/tri, chute de tension, facteurs de
correction, adiabatique, cas limites), bilan de puissance (Ku/Ks, multi-tableaux, calibre de tête),
devis (génération, overrides, lignes libres, remise/TVA), outils (condensateurs, IRVE, conversions),
génération PDF/Excel (signatures, tailles, contenu), authentification (hachage, secrets,
démonstration) et stockage (normalisation durcie d'un JSON importé, sérialisation, noms de fichiers).

---

## 8. Structure du projet

```
voltplan/
├── app.py                      # Point d'entrée : session, auth, sidebar, routage
├── requirements.txt
├── Dockerfile                  # Image de production (Streamlit, port 8501/PORT)
├── .dockerignore               # Exclut .venv, tests et secrets de l'image
├── README.md
├── .streamlit/
│   ├── config.toml             # Thème Streamlit (teal #0f766e, fond #f4f6f8)
│   └── secrets.toml.example    # Modèle d'authentification
├── assets/                     # Logo, marque, favicon
├── core/
│   ├── config.py               # Marque, devise (XOF), navigation, identifiants démo
│   ├── cable.py                # Dimensionnement NF C 15-100 (tables, facteurs, calculs)
│   ├── load.py                 # Bilan de puissance multi-tableaux
│   ├── pricing.py              # Barème de prix indicatifs (XOF)
│   ├── quote.py                # Nomenclature, overrides, lignes libres, totaux
│   ├── tools.py                # Condensateurs, IRVE, convertisseur
│   ├── reporting.py            # PDF (fpdf2) et Excel (openpyxl)
│   ├── storage.py              # Modèle projet, normalisation, import/export JSON
│   ├── demo.py                 # Projet d'exemple « Résidence Les Oliviers »
│   ├── auth.py                 # PBKDF2-SHA256, secrets / env / démo
│   └── ui.py                   # CSS, composants HTML (KPI, tableaux, barres), helpers
├── views/
│   ├── login.py                # Écran de connexion
│   ├── dashboard.py            # Tableau de bord
│   ├── cables.py               # Carnet de câbles
│   ├── bilan.py                # Bilan de puissance
│   ├── devis.py                # Nomenclature & devis
│   ├── outils.py               # Outils
│   └── guide.py                # Guide & hypothèses
├── scripts/
│   ├── hash_password.py        # Génère une empreinte pour secrets.toml
│   └── make_logo.py            # Régénère les logos (Pillow)
└── tests/                      # Suite pytest (109 tests)
```

---

## 9. Hébergement et déploiement

L'application est sans état serveur : chaque session navigateur conserve son projet en mémoire,
les exports PDF/Excel sont générés à la demande. Trois options, de la plus simple à la plus
maîtrisée.

### 9.1 Streamlit Community Cloud (gratuit, recommandé pour démarrer)

1. Publiez le dossier sur un dépôt GitHub (public ou privé). `.streamlit/secrets.toml` et `.venv/`
   sont ignorés par `.gitignore` : ne versionnez jamais vos secrets ni votre environnement virtuel.
   Sans Git installé, installez [Git for Windows](https://git-scm.com/download/win) ou
   [GitHub Desktop](https://desktop.github.com/), ou déposez les fichiers via **Add file → Upload
   files** sur GitHub (sans `.venv/`, `__pycache__/`, `.pytest_cache/`, `tests/`).
2. Sur [share.streamlit.io](https://share.streamlit.io), créez une application pointant vers
   `app.py` (branche principale, `requirements.txt` à la racine du dépôt).
3. Dans **Settings → Secrets**, collez le bloc `[auth]` généré par `scripts/hash_password.py`
   (voir §3). Sans ce bloc, l'application reste en **mode démonstration public**.
4. Redémarrez l'application après modification des secrets.

Limites du palier gratuit : mise en veille après inactivité (réveil à la première visite),
1 Go de RAM, URL publique protégée par l'écran de connexion.

### 9.2 Conteneur Docker (Render, Railway, VPS…)

Le projet fournit un `Dockerfile` (utilisateur non root, healthcheck `/_stcore/health`,
port `PORT` ou 8501) et un `.dockerignore` qui exclut les secrets.

```powershell
# Construction et exécution locales (Docker Desktop requis)
docker build -t voltplan .
docker run -d --name voltplan -p 8501:8501 -e "VOLTPLAN_USERS=admin:pbkdf2_sha256$260000$<sel>$<empreinte>" voltplan
```

- **Render / Railway** : déployez le dépôt GitHub en type *Docker* (ou commande de démarrage
  `streamlit run app.py --server.port $PORT --server.address 0.0.0.0 --server.headless true`),
  puis renseignez la variable d'environnement `VOLTPLAN_USERS` (format `user:empreinte`, plusieurs
  comptes séparés par des virgules). Ces plateformes fournissent HTTPS automatiquement.
- **VPS (OVH, Hetzner, Contabo…)** : copiez le projet (SFTP/`scp`), installez Docker, lancez le
  conteneur avec `--restart unless-stopped` et publiez-le derrière un reverse proxy HTTPS
  (Caddy : `votre-domaine.fr { reverse_proxy 127.0.0.1:8501 }`, certificats Let's Encrypt
  automatiques).
- **Sans Docker sur un VPS Windows/Linux** : `python -m venv .venv`, installez `requirements.txt`,
  puis `streamlit run app.py --server.address 0.0.0.0 --server.port 8501 --server.headless true`
  (service systemd ou tâche planifiée pour le démarrage automatique).

### 9.3 Depuis ce poste (réseau local ou tunnel Cloudflare)

- **Réseau de la société** : `streamlit run app.py --server.address 0.0.0.0 --server.port 8501`
  puis ouvrez `http://<IP-du-poste>:8501` depuis les autres postes. Le pare-feu Windows doit
  autoriser le port 8501.
- **Accès Internet sans ouvrir de port** : [Cloudflare Tunnel](https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/)
  (`cloudflared tunnel --url http://localhost:8501` pour une URL temporaire, ou un tunnel nommé
  avec votre domaine pour une URL permanente en HTTPS).

Dans les deux cas le poste doit rester allumé, et `VOLTPLAN_USERS` ou `.streamlit/secrets.toml`
doivent être configurés.

### 9.4 À vérifier avant d'ouvrir l'accès

- Le compte de démonstration `demo` / `voltplan2026` **ne doit pas rester actif** : définissez au
  moins un utilisateur dans `[auth] users` ou `VOLTPLAN_USERS`.
- `.streamlit/secrets.toml` ne doit jamais être commité ni copié dans une image Docker.
- Les projets clients ne sont pas stockés côté serveur : chaque utilisateur exporte son JSON pour
  conserver son travail.

---

## 10. Personnalisation

| Élément | Où |
| --- | --- |
| Nom, devise, version, identifiants de démonstration | `core/config.py` (`APP_NAME`, `DEVISE`, `DEMO_USER`, `DEMO_PASSWORD`…) |
| Couleurs, typographie, mise en page responsive | `core/ui.py` (feuille CSS injectée) + `.streamlit/config.toml` |
| Prix indicatifs (câbles, disjoncteurs, main d'œuvre) | `core/pricing.py` |
| Tables normatives (courants admissibles, coefficients, calibres, sections) | `core/cable.py` |
| Logos et favicon | `assets/` (régénérables via `scripts/make_logo.py`) |

---

## 11. Limites connues

- Régime permanent établi, charges linéaires : pas de calcul de sélectivité ni de courbes de
  déclenchement ; les pointes de démarrage des moteurs ne sont pas simulées.
- La vérification adiabatique nécessite un courant de court-circuit et une durée de coupure saisis
  par l'utilisateur ; sinon elle est signalée comme non vérifiée.
- Les courants admissibles sont des valeurs de travail inspirées de la NF C 15-100 : à confronter
  au texte officiel et aux conditions réelles de pose.
- Ne traite ni les schémas de liaison à la terre, ni les locaux à risques particuliers, ni la
  protection foudre.
- Les prix sont des ordres de grandeur indicatifs, hors pose, à adapter à chaque marché.
- Les données du projet restent dans la session du navigateur : exporter régulièrement le JSON.

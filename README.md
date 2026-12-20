# Biométries_victimes — Plateforme biométrique multimodale de confiance numérique

**Identification des victimes à partir de données biométriques (visage et empreintes digitales) après une catastrophe naturelle au Maroc.**

Projet académique du module **Biométrie et Confiance Numérique** — ENSET Mohammedia, Université Hassan II de Casablanca.

> ⚠️ **Prototype académique et expérimental.** Ce logiciel n'est pas un système d'identification opérationnel. Il ne doit pas être utilisé pour identifier des personnes réelles sans validation juridique, éthique et technique supplémentaire. Voir [12. Sécurité et données de démonstration](#12-sécurité-et-données-de-démonstration).

---

## Sommaire

1. [Présentation du projet](#1-présentation-du-projet)
2. [Fonctionnalités principales](#2-fonctionnalités-principales)
3. [Architecture technique](#3-architecture-technique)
4. [Technologies utilisées](#4-technologies-utilisées)
5. [Prérequis](#5-prérequis)
6. [Installation et configuration](#6-installation-et-configuration)
7. [Exécution du projet](#7-exécution-du-projet)
8. [Vérification du fonctionnement](#8-vérification-du-fonctionnement)
9. [Arrêt du projet](#9-arrêt-du-projet)
10. [Réinitialisation de l'environnement](#10-réinitialisation-de-lenvironnement)
11. [Structure du projet](#11-structure-du-projet)
12. [Sécurité et données de démonstration](#12-sécurité-et-données-de-démonstration)
13. [Dépannage](#13-dépannage)
14. [Documentation complémentaire](#14-documentation-complémentaire)
15. [Équipe et organisation du travail](#15-équipe-et-organisation-du-travail)
16. [Limites connues](#16-limites-connues)

---

## 1. Présentation du projet

### Nom du projet

**Biométries_victimes** (`biometrie-victimes`) — plateforme biométrique multimodale de confiance numérique.

### Contexte et problématique

Après une catastrophe naturelle (séisme, inondation…), des victimes sont inconscientes, incapables de communiquer leur identité, ou dépourvues de papiers. Les autorités doivent pouvoir rapprocher des acquisitions biométriques d'un registre de personnes disparues, tout en garantissant la confidentialité des données, l'intégrité des traitements et la traçabilité des décisions.

### Objectif général

Développer un **prototype** de plateforme sécurisée capable de :

- authentifier fortement les opérateurs habilités ;
- enrôler des références biométriques de victimes sous forme pseudonymisée et chiffrée ;
- comparer une acquisition à un sujet connu (**vérification 1:1**) ou à tout le registre (**identification 1:N expérimentale**) ;
- fusionner les scores visage et empreinte ;
- proposer des candidats à un opérateur humain, qui valide ou rejette chaque correspondance ;
- journaliser les opérations dans un journal d'audit chaîné et vérifiable.

### Description succincte de la solution

Un monolithe modulaire **FastAPI** (Python) expose une API REST consommée par une interface **React**. Les références biométriques sont chiffrées en AES-256-GCM avant stockage dans une base **SQLite**. L'authentification combine mot de passe (Argon2id), TOTP et, pour les écritures sensibles, une signature **ECDSA P-256** générée dans le navigateur. Les décisions d'identification sont signées en HMAC et doivent être validées par un humain.

### Caractère académique

Le projet est un prototype expérimental réalisé par quatre étudiants en cybersécurité. Aucune donnée de victime réelle n'est utilisée. Aucune conformité réglementaire (par exemple à la loi marocaine n° 09-08) n'est revendiquée.

---

## 2. Fonctionnalités principales

| Fonctionnalité | État réel | Précisions |
|---|---|---|
| Gestion des opérateurs | ✅ Implémenté | Création, liste, suspension, révocation par ADMIN ; enregistrement de clé publique ; secret TOTP affiché une seule fois |
| Authentification | ✅ Implémenté | Mot de passe (Argon2id) + TOTP ; verrouillage après 5 échecs (15 min) ; jetons JWT accès/refresh avec rotation du refresh |
| Gestion des victimes (sujets) | ✅ Implémenté | Enrôlement visage et/ou empreinte, pseudonyme `P-…`, versionnement des gabarits, liste, métadonnées, révocation, suppression |
| Reconnaissance faciale | ✅ Implémenté (moteur) | InsightFace `buffalo_l` (SCRFD + ArcFace), embedding 512-d, similarité cosinus, contrôle qualité |
| Empreintes digitales | ✅ Implémenté, ⚠️ performances expérimentales | Amélioration Gabor + SIFT + RANSAC ; contrôle qualité très sélectif |
| Fusion multimodale | ✅ Implémenté | Normalisation min-max + somme pondérée (configurable) ; repli mono-modal |
| Décision et gestion des résultats | ✅ Implémenté | Zones `ACCEPT` / `REVIEW` / `REJECT`, classement top-K, marquage d'ambiguïté, décision signée par candidat |
| Validation humaine | ✅ Implémenté | Confirmation ou rejet de chaque candidat, commentaire, une seule validation possible |
| Contrôle d'accès (RBAC) | ✅ Implémenté | Quatre rôles : `ADMIN`, `ENROLLER`, `IDENTIFIER`, `AUDITOR` ; refus par défaut |
| Preuve cryptographique et anti-rejeu | ✅ Implémenté | Défi ECDSA P-256 sur les écritures sensibles ; nonce à usage unique et horodatage (±60 s) |
| Chiffrement et pseudonymisation | ✅ Implémenté | AES-256-GCM en enveloppe (DEK par gabarit, KEK maître) ; pseudonymes HMAC-SHA256 ; identité éventuelle chiffrée séparément |
| Journalisation et traçabilité | ✅ Implémenté | Journal `audit_log` chaîné SHA-256, append-only, API de lecture et de vérification (AUDITOR) |
| Mode dégradé | ⚠️ Partiel | Le frontend masque certaines actions, mais le backend n'applique pas encore de privilèges réduits (voir [16](#16-limites-connues)) |
| Liveness / anti-spoofing | ❌ Non implémenté | Aucune détection de présentation ; prévu pour une version ultérieure |
| Identification 1:N | ⚠️ Expérimental | Balayage linéaire de la galerie ; adapté à un prototype de petite taille, non évalué à grande échelle |
| Lecture des identités chiffrées | ❌ Non exposée | La table `identity_map` est alimentée mais aucune route API ne la consulte |

---

## 3. Architecture technique

```
Navigateur
  SPA React + WebCrypto (clé privée ECDSA non exportable, stockée en IndexedDB)
        │ HTTPS (Docker) ou HTTP local (Vite)
        ▼
Reverse proxy Caddy — TLS, HSTS, CSP, nosniff            proxy/Caddyfile
        │ /api/* → backend:8000
        ▼
Backend FastAPI (monolithe modulaire)                     backend/app/main.py
  ├── api/          routes REST, schémas Pydantic, validation des uploads
  ├── security/     mots de passe, TOTP, JWT, RBAC, défi ECDSA, anti-rejeu
  ├── biometrics/   face/, fingerprint/, fusion/
  ├── decision/     seuils, zones, classement, intégrité HMAC
  ├── storage/      modèles ORM, chiffrement enveloppe, pseudonymisation
  ├── audit/        journal chaîné SHA-256, vérificateur
  ├── services/     orchestration matching et décisions
  └── core/         configuration, clés, AEAD, base, erreurs, logs, rate limit
        │
        ▼
SQLite (backend/data/biometric.db par défaut)
```

### Backend

- **Framework** : FastAPI, Pydantic v2, SQLAlchemy 2, SQLite.
- **Modules** : `backend/app/` (77 fichiers Python).
- **Séparation des responsabilités** : `biometrics` ne connaît ni la base ni l'API ; `storage` ne connaît pas les algorithmes biométriques ; `decision` ne manipule que des scores ; `security` ne contient pas de logique biométrique.
- **Point d'entrée** : `backend/app/main.py` (`app = create_app()`), qui monte les routeurs et gère le cycle de vie (création des tables au démarrage).

### Frontend

- SPA React 18 avec routage `react-router-dom`.
- `frontend/src/pages/` : Login, Dashboard, Enroll, Subjects, Verify, Identify, Admin, Audit, Forbidden, NotFound.
- `frontend/src/components/` : Layout, ProtectedRoute, KeyActivation, ImagePicker, ErrorBanner, ZoneBadge, Spinner.
- `frontend/src/crypto/` : génération de clés WebCrypto ECDSA P-256 (clé privée non exportable), signature des défis, stockage IndexedDB.
- `frontend/src/api/` : client HTTP central (timeout, rafraîchissement du jeton, signature des défis, mode simulé de développement).
- `frontend/src/state/session.js` : jetons conservés **en mémoire uniquement** (aucun `localStorage`).

### Base de données

SQLite (fichier), initialisée automatiquement au démarrage. **Aucune migration** n'est utilisée : le schéma est créé par `Base.metadata.create_all` (`backend/app/core/db.py::init_db`). Huit tables :

`operators`, `subjects`, `identity_map`, `templates`, `nonces`, `revoked_tokens`, `decisions`, `audit_log`.

### Modules biométriques

- **Visage** (`backend/app/biometrics/face/`) : décodage sécurisé en mémoire, détection InsightFace, contrôle qualité (un seul visage, ≥ 80 px, netteté, confiance), embedding ArcFace 512-d normalisé L2, score cosinus.
- **Empreinte** (`backend/app/biometrics/fingerprint/`) : décodage BMP/JPEG/PNG/TIFF, contrôle qualité, amélioration Gabor, extraction SIFT (12 à 80 points clés), appariement symétrique avec ratio de Lowe 0,75 et RANSAC, score = inliers / min(points A, points B).
- **Fusion** (`backend/app/biometrics/fusion/`) : normalisation min-max puis somme pondérée ; une seule modalité disponible → son score normalisé sans pondération.

### Mécanismes de sécurité

- Argon2id pour les mots de passe ; TOTP chiffré par une clé dérivée de la KEK (HKDF-SHA256).
- JWT HS256 : `pre_token` 5 min, `access_token` 15 min, `refresh_token` 8 h avec rotation et révocation.
- RBAC centralisé (`backend/app/security/rbac.py`) et vérification du statut de l'opérateur à chaque requête.
- Défi ECDSA P-256 : nonce serveur de 128 bits, TTL 60 s, usage unique atomique, maximum 5 nonces actifs par opérateur.
- Chiffrement AES-256-GCM en enveloppe : DEK aléatoire par gabarit, chiffrée par la KEK ; AAD = `pseudonyme|modalité|version`.
- Quatre clés distinctes (KEK, JWT, pseudonymisation, décision) stockées hors du dépôt.
- Journal d'audit append-only (déclencheurs SQLite) avec chaîne SHA-256 et vérificateur.
- Signature HMAC-SHA256 des décisions d'identification, vérifiée avant validation humaine.
- Masquage des données sensibles dans les journaux techniques ; assainissement des détails d'audit.
- Limitation de débit (10/min par IP) sur `/auth/login` et `/auth/totp`.

---

## 4. Technologies utilisées

Versions telles que déclarées dans le dépôt et vérifiées dans l'environnement d'audit.

### Langages

| Technologie | Version |
|---|---|
| Python | 3.11 (référence CI/Docker) ; 3.14.4 également utilisée et testée localement |
| JavaScript / JSX | React 18 (via Vite) |
| SQL | SQLite |

### Frameworks et bibliothèques principales

| Composant | Version |
|---|---|
| FastAPI | 0.165.1 |
| Uvicorn | 0.55.0 |
| Pydantic / pydantic-settings | 2.14.4 / 2.16.4 |
| SQLAlchemy | 2.1.9 |
| cryptography | 51.0.1 |
| argon2-cffi | 25.1.0 |
| PyJWT | 2.15.1 |
| pyotp | 2.12.4 |
| slowapi | 0.1.10 |
| python-multipart | 0.0.34 |
| NumPy | 2.4.6 |
| OpenCV (`opencv-python`) | 5.1.0.95 |
| Pillow | 13.0.0 |
| fingerprint-enhancer | 0.0.14 |
| InsightFace / ONNX Runtime | 2.1 / 1.32.0 (`requirements-face.txt`) |

### Frontend

| Composant | Version |
|---|---|
| React / React DOM | 18.3.1 |
| react-router-dom | 6.30.6 |
| Vite | 8.4.1 |
| Vitest | 5.1.2 |
| ESLint | 9.39.5 |

### Base de données

SQLite via SQLAlchemy 2 (aucun serveur de base de données séparé).

### Outils de développement et de test

`pytest` 9.2.0, `pytest-cov` 7.1.0, `httpx` 0.29.0, `ruff` 0.17.6, `bandit` 1.9.4, `pip-audit` 2.10.1, `@testing-library/react`, `jsdom`.

### Outils de conteneurisation (facultatif)

Docker 29.x et Docker Compose ; images `python:3.11-slim`, `node:22-alpine`, `nginx:1.27-alpine`, `caddy:2.7`.

### Outils d'évaluation

`pandas` 3.1.0, `matplotlib` 3.11.2, `scikit-learn` 1.9.1 (`eval/requirements-eval.txt`).

---

## 5. Prérequis

| Prérequis | Nécessité | Version / remarque |
|---|---|---|
| Git | Obligatoire | Pour récupérer le dépôt |
| Python | Obligatoire | 3.11 (référence CI/Docker) ; 3.14.4 vérifiée localement. Aucune version minimale n'est déclarée dans `requirements.txt` |
| pip | Obligatoire | Fourni avec Python |
| Node.js + npm | Obligatoire pour le frontend | Node 24.16.0 et npm 11.15.0 utilisés lors de la vérification ; `package.json` ne déclare aucune contrainte `engines` |
| Système d'exploitation | Recommandé | **Windows 11 vérifié** ; scripts `.sh` en Bash (Linux/macOS ou Git Bash) ; Linux/macOS non vérifiés dans cet audit |
| Docker + Docker Compose | Facultatif | Pour l'exécution conteneurisée ; 29.9.2 installé, configuration validée, stack non démarrée |
| mkcert | Facultatif | Nécessaire à `scripts/gen_certs.sh` pour le TLS local (absent de la machine d'audit) |
| Navigateur | Obligatoire | Navigateur supportant WebCrypto (Chrome, Firefox, Edge récents) ; contexte sécurisé HTTPS ou `localhost` requis pour WebCrypto |
| Espace disque | Recommandé | Modèle visage ~275 Mo ; datasets d'évaluation ~400 Mo ; dépendances quelques centaines de Mo |
| GPU | Non requis | Tout tourne sur CPU (ONNX Runtime CPU) |

---

## 6. Installation et configuration

Toutes les commandes partent de la racine du dépôt sauf indication contraire.

### Étape 1 : Récupération du code source

```bash
git clone https://github.com/HajarBenbounjima04/biometrie-victimes.git
cd biometrie-victimes
```

Le dépôt utilise Git et GitHub ; les données biométriques, les modèles, les clés et les fichiers `.env` ne sont **pas** versionnés.

### Étape 2 : Configuration de l'environnement

Un modèle de configuration existe à la racine : `.env.example`.

```bash
# Linux / macOS / Git Bash
cp .env.example .env

# Windows PowerShell
Copy-Item .env.example .env
```

> ⚠️ **Correction manuelle obligatoire dans le fichier `.env` :** `ALLOWED_ORIGINS` doit être une liste **JSON** entre guillemets simples en shell ou directement dans le fichier :
>
> ```dotenv
> ALLOWED_ORIGINS=["http://localhost:5173"]
> ```
>
> Tel quel, `.env.example` contient `ALLOWED_ORIGINS=https://localhost:8443`, ce qui provoque l'erreur `error parsing value for field "allowed_origins"` au démarrage. Pour l'usage local avec Vite, utilisez `["http://localhost:5173"]` ; pour l'usage Docker via Caddy, `["https://localhost:8443"]`.

Variables lues par le backend (`backend/app/core/config.py`) :

| Variable | Rôle | Valeur de développement attendue |
|---|---|---|
| `ENV` | Environnement | `development` (ou `test` pour les tests ; `production` désactive `/docs`) |
| `DATABASE_URL` | URL SQLAlchemy | `sqlite:///backend/data/biometric.db` |
| `KEK_PATH` | Fichier de la KEK (32 octets) | `secrets/dev/kek.key` |
| `JWT_SECRET_PATH` | Fichier du secret JWT | `secrets/dev/jwt.key` |
| `PSEUDO_KEY_PATH` | Fichier de la clé HMAC de pseudonymisation | `secrets/dev/pseudo.key` |
| `DECISION_KEY_PATH` | Fichier de la clé HMAC des décisions | `secrets/dev/decision.key` |
| `ALLOWED_ORIGINS` | Origines CORS autorisées | `["http://localhost:5173"]` (JSON obligatoire) |
| `DATA_DIR` | Chemin local des datasets (évaluation uniquement) | `./datasets` |
| `CHALLENGE_STUB` | Contourne le défi ECDSA **uniquement si `ENV=test`** | Absent de `.env.example` ; défaut `true`. Laisser `false` hors tests |

Les clés (`KEK_PATH`, etc.) sont des fichiers binaires de 32 octets générés à l'étape suivante. **Ne jamais les versionner ni les partager.**

Configuration facultative du frontend (`frontend/.env.example`) :

| Variable | Rôle | Défaut |
|---|---|---|
| `VITE_API_URL` | URL de base de l'API | `/api` (proxy Vite vers le backend) |
| `VITE_MOCK` | Active les réponses simulées de développement | `false` |

Pour utiliser ces variables dans le frontend :

```bash
cd frontend
cp .env.example .env    # facultatif : les valeurs par défaut suffisent en développement local
cd ..
```

### Étape 3 : Installation du backend

```bash
# 1. Environnement virtuel
python -m venv backend/.venv

# 2. Activation
# Windows PowerShell
backend\.venv\Scripts\Activate.ps1
# Windows cmd
backend\.venv\Scripts\activate.bat
# Linux / macOS
source backend/.venv/bin/activate

# 3. Mise à jour de pip
python -m pip install --upgrade pip

# 4. Dépendances cœur
pip install -r backend/requirements.txt

# 5. Dépendances du moteur visage (nécessaires à l'enrôlement/vérification faciale)
pip install -r backend/requirements-face.txt

# 6. Dépendances de test (pytest, httpx, ruff, bandit…)
pip install -r backend/requirements-dev.txt
```

> `requirements-face.txt` inclut déjà `requirements.txt`. L'installation de `requirements-face.txt` est indispensable pour utiliser le visage (InsightFace + ONNX Runtime) ; sans elle, le backend démarre mais toute opération faciale renvoie une erreur 503 générique.

Génération des clés de développement :

```bash
python scripts/gen_dev_keys.py
```

> Sous Windows, si le script affiche `UnicodeEncodeError: 'charmap' codec…`, définissez l'encodage UTF-8 avant de l'exécuter :
> ```powershell
> $env:PYTHONIOENCODING="utf-8"
> python scripts/gen_dev_keys.py
> ```

Téléchargement des poids du modèle visage (`buffalo_l`, ~275 Mo) :

```bash
python scripts/download_models.py
```

Les poids sont enregistrés dans `~/.insightface/models/buffalo_l` et vérifiés par SHA-256. Ils ne sont jamais versionnés. Leur licence d'utilisation est à vérifier avant tout usage hors recherche.

### Étape 4 : Initialisation de la base de données

**Aucune commande n'est nécessaire.** La base SQLite est créée automatiquement au premier démarrage du backend :

- le fichier indiqué par `DATABASE_URL` (par défaut `backend/data/biometric.db`) ;
- les 8 tables via `init_db()` (`backend/app/main.py`, `lifespan`).

Il n'existe **pas de migrations** (pas d'Alembic) : le schéma est créé si les tables n'existent pas.

Création du premier compte administrateur (à exécuter une fois, avec l'environnement virtuel activé) :

```bash
python scripts/create_admin.py admin '<mot-de-passe>'
```

- Le mot de passe doit contenir **entre 12 et 128 caractères**.
- Le script affiche **une seule fois** le secret TOTP et l'URI de provisioning : conservez-les pour configurer votre application d'authentification (Google Authenticator, Aegis, etc.).
- Sous Windows, même précaution d'encodage que ci-dessus (`$env:PYTHONIOENCODING="utf-8"`).

### Étape 5 : Installation du frontend

```bash
cd frontend
npm ci          # installation reproductible depuis package-lock.json
# ou : npm install
cd ..
```

Le frontend n'a pas besoin d'être compilé pour le développement. Pour un build de production :

```bash
cd frontend
npm run build   # génère frontend/dist/
```

---

## 7. Exécution du projet

Le backend et le frontend se lancent dans **deux terminaux différents** (environnement virtuel activé dans le premier).

### 7.1 Backend

Depuis la racine du dépôt :

```bash
uvicorn app.main:app --app-dir backend --reload --reload-dir backend --port 8000
```

| Élément | Valeur |
|---|---|
| URL de l'API | `http://127.0.0.1:8000` |
| Swagger / OpenAPI | `http://127.0.0.1:8000/docs` et `http://127.0.0.1:8000/openapi.json` (désactivés si `ENV=production`) |
| Endpoint de santé | `http://127.0.0.1:8000/health` |
| Base de données | `backend/data/biometric.db` (créé au démarrage) |

### 7.2 Frontend

Depuis `frontend/` :

```bash
npm run dev
```

| Élément | Valeur |
|---|---|
| URL de l'application | `http://localhost:5173` |
| Proxy API | `/api` → `http://127.0.0.1:8000` (configuré dans `frontend/vite.config.js`) |

Le navigateur doit ouvrir `http://localhost:5173` (et non le port 8000). WebCrypto exige `localhost` ou HTTPS.

### 7.3 Docker Compose (méthode configurée, avec limites)

La stack Docker est décrite dans `docker-compose.yml` (services `backend`, `frontend`, `proxy` Caddy). Elle nécessite au préalable :

```bash
# 1. Clés de développement (voir étape 3)
python scripts/gen_dev_keys.py

# 2. Certificats TLS locaux (mkcert requis)
bash scripts/gen_certs.sh
```

Puis :

```bash
docker compose up --build
```

| Élément | Valeur |
|---|---|
| Application | `https://localhost:8443` |
| Redirection HTTP → HTTPS | `http://localhost:8080` (code 308) |
| API via proxy | `https://localhost:8443/api/...` |

**Limites connues de la méthode Docker :**

- `backend/Dockerfile` n'installe que `requirements.txt` : InsightFace et ONNX Runtime sont absents de l'image, donc les opérations faciales renverront 503. Pour un usage complet du visage, il faudra ajouter `pip install -r requirements-face.txt` à l'image (non corrigé dans ce dépôt).
- Les certificats (`certs/`) et les clés (`secrets/`) sont obligatoires mais ne sont pas versionnés : sans les étapes ci-dessus, Caddy ou le backend échouent au démarrage.
- `docker compose up` n'a pas été exécuté lors de la vérification ; seule la syntaxe (`docker compose config`) a été validée.

Commandes utiles :

```bash
docker compose config    # vérifier la configuration résolue
docker compose up --build
docker compose ps
docker compose logs -f backend
```

### 7.4 Résumé des ports

| Service | Port |
|---|---|
| Backend local (uvicorn) | 8000 |
| Frontend local (Vite) | 5173 |
| Proxy HTTP (Docker) | 8080 |
| Proxy HTTPS (Docker) | 8443 |
| Frontend conteneurisé (nginx) | 5173 (interne) |

---

## 8. Vérification du fonctionnement

### 8.1 Backend

```bash
curl http://127.0.0.1:8000/health
```

Résultat attendu (vérifié) :

```json
{"status":"ok"}
```

Puis ouvrir `http://127.0.0.1:8000/docs` pour consulter les 21 opérations de l'API.

### 8.2 Frontend

Ouvrir `http://localhost:5173` : la page de connexion s'affiche. Un `curl http://localhost:5173` doit renvoyer la page HTML avec un code HTTP 200 (vérifié sur le serveur de développement Vite).

### 8.3 Base de données

Au premier démarrage, vérifier la création du fichier (par défaut `backend/data/biometric.db`). Les 8 tables sont créées automatiquement. Exemple de vérification en lecture seule :

```bash
python -c "import sqlite3; c=sqlite3.connect('file:backend/data/biometric.db?mode=ro', uri=True); print(sorted(r[0] for r in c.execute(\"select name from sqlite_master where type='table'\")))"
```

### 8.4 Tests automatisés

```bash
# Backend
cd backend
pytest -q

# Frontend (dans un autre terminal)
cd frontend
npm test
```

Résultats de référence (vérifiés) :

| Suite | Résultat attendu |
|---|---|
| Backend | `506 passed, 5 skipped` (les 5 tests ignorés concernent le vrai modèle visage et nécessitent `FACE_MODEL_TESTS=1` et `requirements-face.txt`) |
| Frontend | `41 passed` (16 fichiers de test) |

> Sur une machine sans InsightFace installé, le module de test du modèle visage est ignoré d'un bloc (`1 skipped` au lieu de 5). Les 4 tests des scripts d'évaluation exigent `eval/requirements-eval.txt` ; sans lui, la collecte échoue avec `ModuleNotFoundError: matplotlib`.

Tests supplémentaires :

```bash
# Modèle visage réel (télécharge ~280 Mo la première fois)
# Windows PowerShell : $env:FACE_MODEL_TESTS=1
FACE_MODEL_TESTS=1 pytest tests/biometrics/test_face_embedder.py -q

# Qualité du code
cd backend
ruff check app
bandit -q -r app -ll

# Frontend
cd frontend
npm run lint
npm run build
```

### 8.5 Évaluation biométrique (facultatif, avancé)

Les scripts d'évaluation sont dans `eval/` et nécessitent les jeux de données locaux (voir [12](#12-sécurité-et-données-de-démonstration) et `eval/README.md`) :

```bash
pip install -r eval/requirements-eval.txt
python -m eval.prepare_dataset --data-dir ./datasets
python -m eval.run_all --split dev
```

> ⚠️ `eval.run_all --split dev` réécrit `backend/config/fusion.json` et `backend/config/thresholds.json` (réglage et calibration). Ne l'exécutez pas si vous devez conserver les paramètres gelés. L'exécution finale `python -m eval.run_all --split test --frozen` est réservée à l'évaluation et vérifie les SHA-256 du gel.

### 8.6 Docker

```bash
bash scripts/check_tls.sh   # redirection HTTPS, en-têtes, refus TLS 1.1, absence de l'en-tête Server
```

Cette vérification exige la stack Docker démarrée et les certificats locaux.

---

## 9. Arrêt du projet

| Composant | Procédure |
|---|---|
| Backend (uvicorn) | `Ctrl+C` dans le terminal |
| Frontend (Vite) | `Ctrl+C` dans le terminal |
| Conteneurs Docker | `docker compose down` |
| Volumes Docker (⚠️ destructif) | `docker compose down -v` supprime aussi les volumes `caddy_data` / `caddy_config` |

---

## 10. Réinitialisation de l'environnement

> ⚠️ **Commandes destructives.** Elles suppriment des données locales de développement. Elles ne sont **pas** exécutées par ce document ; à lancer en connaissance de cause.

| Objectif | Commande (Git Bash / Linux) | Commande (PowerShell) | Conséquence |
|---|---|---|---|
| Réinitialiser la base | `rm -f backend/data/biometric.db*` | `Remove-Item backend/data/biometric.db*` | Perte des sujets, opérateurs, décisions et journaux locaux |
| Régénérer les clés | `rm -rf secrets/dev` puis `python scripts/gen_dev_keys.py` | `Remove-Item -Recurse secrets/dev` puis `python scripts/gen_dev_keys.py` | Les gabarits chiffrés avec l'ancienne KEK deviennent illisibles |
| Régénérer les certificats | `rm -rf certs` puis `bash scripts/gen_certs.sh` | `Remove-Item -Recurse certs` puis `bash scripts/gen_certs.sh` | Certificats TLS locaux perdus |
| Vider le cache d'évaluation | `rm -rf eval/cache` | `Remove-Item -Recurse eval/cache` | Recalcul complet des scores |
| Régénérer le manifeste | `rm eval/subjects.csv` puis `python -m eval.prepare_dataset --data-dir ./datasets` | `Remove-Item eval/subjects.csv` puis `python -m eval.prepare_dataset --data-dir ./datasets` | Manifeste local reconstruit |
| Réinstaller le backend | `rm -rf backend/.venv` puis recréer | `Remove-Item -Recurse backend/.venv` | Environnement virtuel supprimé |
| Réinstaller le frontend | `rm -rf frontend/node_modules frontend/dist` | `Remove-Item -Recurse frontend/node_modules,frontend/dist` | Dépendances et build supprimés |
| Tout arrêter et nettoyer Docker | `docker compose down -v` | idem | Conteneurs, réseaux et volumes du projet supprimés |

Après une réinitialisation complète : refaire les sections 6.2, 6.4 puis 7.

---

## 11. Structure du projet

```
biometrie-victimes/
├── backend/
│   ├── app/                  code du backend
│   │   ├── api/              routes REST, schémas, validation
│   │   ├── audit/            journal chaîné SHA-256
│   │   ├── biometrics/       face/, fingerprint/, fusion/
│   │   ├── core/             config, clés, AEAD, base, erreurs, logs
│   │   ├── decision/         seuils, zones, classement, HMAC
│   │   ├── security/         auth, RBAC, défi, rejeu, sessions
│   │   ├── services/         orchestration matching/décisions
│   │   ├── storage/          modèles ORM, chiffrement, pseudonymisation
│   │   └── main.py           point d'entrée FastAPI
│   ├── config/              fusion.json, thresholds.json (paramètres gelés)
│   ├── spikes/              expérimentations visage et empreintes
│   ├── tests/               unit/, integration/, security/, biometrics/
│   ├── Dockerfile
│   ├── pyproject.toml       configuration pytest/ruff/bandit
│   ├── requirements.txt     dépendances cœur
│   ├── requirements-face.txt dépendances du moteur visage
│   └── requirements-dev.txt dépendances de test et d'analyse
├── frontend/
│   ├── src/                 pages/, components/, crypto/, api/, state/
│   ├── scripts/             génération de vecteur WebCrypto
│   ├── package.json / package-lock.json
│   ├── vite.config.js       proxy /api et configuration Vitest
│   ├── eslint.config.js
│   ├── nginx.conf
│   └── Dockerfile
├── eval/                    scripts et résultats d'évaluation biométrique
│   ├── results/             résultats agrégés TEST figés (versionnés)
│   └── README.md            procédure d'évaluation
├── docs/                    documentation du projet et preuves
├── scripts/                 create_admin.py, gen_dev_keys.py, download_models.py,
│                            gen_certs.sh, check_tls.sh, test_caddy.sh, smoke_e2e.py
├── proxy/Caddyfile          reverse proxy TLS
├── infra/certs/             emplacement des certificats (vide par défaut)
├── docker-compose.yml
├── .env.example
├── .gitignore
└── README.md
```

---

## 12. Sécurité et données de démonstration

### Données utilisables pour les tests

- Images synthétiques ou jeux de données publics à usage de recherche : **LFW** (`lfw_funneled`) pour les visages et **FVC2000/2002/2004 Set B** (`DB1_B..DB3_B`) pour les empreintes.
- Aucune image n'est versionnée : les datasets restent locaux dans `DATA_DIR` (voir `docs/data.md`).
- **Jamais** de données de victimes réelles, de membres de l'équipe ou de tiers sans consentement écrit.

### Restrictions sur les données biométriques

- Ne jamais committer d'images, de gabarits, de cache d'évaluation (`eval/cache/`), de manifeste réel (`eval/subjects.csv`) ni de base de données.
- Les résultats versionnés sont agrégés et non identifiants.
- LFW et FVC sont destinés à la recherche ; leur redistribution est interdite et leurs licences doivent être respectées (`docs/data.md`).
- Le fichier `.gitignore` exclut déjà `datasets/`, `eval/cache/`, `eval/subjects.csv`, `*.db`, `*.key`, `*.pem`, `secrets/`, `certs/`, `.env`.

### Précautions sur les clés et secrets

- `.env`, `secrets/` et `certs/` ne doivent **jamais** être poussés sur Git ni inclus dans une archive de rendu.
- Les quatre clés (KEK, JWT, pseudonymisation, décision) doivent être distinctes et conservées hors du dépôt.
- Ne jamais réutiliser des clés de production pour les tests ; les clés de développement sont générées localement.
- En cas de doute sur une fuite de clé : la considérer comme compromise et la régénérer (les données chiffrées avec l'ancienne KEK deviennent illisibles).

### Limites d'utilisation du prototype

- **Pas de liveness / anti-spoofing** : une photo présentée à l'écran ou imprimée peut tromper le système si le modèle l'accepte.
- **Identification 1:N expérimentale** : balayage linéaire, non évaluée à grande échelle.
- **Performances non validées** : l'évaluation finale porte sur 4 échantillons TEST valides (2 sujets) ; les chiffres sont descriptifs et ne démontrent aucune performance statistique (voir `docs/evaluation.md`).
- **Seuils calibrés sur un très faible effectif** (78 paires DEV), non prêts pour la production ; la zone `REVIEW` est quasi inexistante.
- **Contrôle qualité des empreintes très sélectif** : une grande majorité des images est rejetée (`FP_LOW_CONTRAST`).
- **Mode dégradé non appliqué côté backend**.
- **Pas de liveness de session** ; le jeton d'accès reste valide jusqu'à son expiration après déconnexion.

### Interdiction d'usage opérationnel

Ce prototype **ne doit pas être utilisé comme système réel d'identification de victimes**. Toute exploitation réelle exigerait au minimum : liveness/anti-spoofing évalué, des données représentatives et des effectifs suffisants, une validation juridique (loi 09-08, CNDP), une politique de conservation, un hébergement sécurisé, un coffre-fort de clés, une supervision et une validation humaine indépendante.

---

## 13. Dépannage

| Symptôme | Cause probable | Solution |
|---|---|---|
| `error parsing value for field "allowed_origins"` | `ALLOWED_ORIGINS` n'est pas du JSON | Écrire `ALLOWED_ORIGINS=["http://localhost:5173"]` dans `.env` |
| `UnicodeEncodeError: 'charmap' codec…` (Windows) | Console cp1252 et emojis des scripts `gen_dev_keys.py` / `create_admin.py` | `$env:PYTHONIOENCODING="utf-8"` avant d'exécuter le script |
| `FileNotFoundError: Clé manquante : …` | Fichiers de clés absents | Lancer `python scripts/gen_dev_keys.py` (avec l'encodage UTF-8 sous Windows) |
| 503 à l'enrôlement visage | InsightFace/ONNX Runtime absents ou modèle absent | `pip install -r backend/requirements-face.txt` puis `python scripts/download_models.py` |
| `FP_LOW_CONTRAST` sur une empreinte | Image trop peu contrastée ou non texturée (seuil qualité sélectif) | Utiliser une image d'empreinte de meilleure qualité ; limite connue du prototype |
| 401 sur une écriture | Défi expiré, nonce déjà utilisé, signature invalide ou clé non activée | Réactiver la clé depuis le tableau de bord, renouveler le défi, se reconnecter |
| 401 « Jeton révoqué » / session expirée | Refresh révoqué ou expiré | Se reconnecter |
| 403 « Droits insuffisants » | Rôle inadapté à la route | Vérifier le rôle (`ADMIN`, `ENROLLER`, `IDENTIFIER`, `AUDITOR`) |
| CORS bloqué dans le navigateur | Origine absente de `ALLOWED_ORIGINS` | Ajouter l'URL exacte du frontend (JSON) |
| `Address already in use` (port 8000/5173/8443) | Un autre processus écoute | Arrêter l'ancien processus ou changer de port (`--port 8001`, `npm run dev -- --port 5174`) |
| `ModuleNotFoundError: matplotlib` pendant pytest | Dépendances d'évaluation manquantes | `pip install -r eval/requirements-eval.txt` |
| Échecs `freeze_guard` / SHA-256 des configurations | Fins de ligne CRLF (checkout Windows) au lieu de LF | Convertir `backend/config/*.json` en LF ; `.gitattributes` ne couvre pas encore ces fichiers |
| Frontend qui ne joint pas l'API | `VITE_API_URL` incorrect ou backend arrêté | Vérifier le proxy Vite (`/api` → `127.0.0.1:8000`) et démarrer le backend |
| `docker compose up` échoue sur les certificats | `certs/localhost.pem` absent | `bash scripts/gen_certs.sh` (mkcert requis) |
| Visage en 503 dans Docker | Dépendances visage absentes de l'image backend | Limite connue : ajouter `requirements-face.txt` au Dockerfile ou exécuter en local |
| `npm ci` échoue | `package-lock.json` incohérent ou Node trop ancien | Utiliser Node 24 (vérifié), ou `npm install` |
| WebCrypto indisponible | Contexte non sécurisé | Utiliser `http://localhost:5173` ou HTTPS |

---

## 14. Documentation complémentaire

Les documents de référence sont dans `docs/` (attention : `Docs/` n'existe pas sur les systèmes sensibles à la casse) :

| Document | Contenu |
|---|---|
| `docs/verification.md` | Guide de vérification/démo : préparation, contrôles, parcours par rôle, clé IDENTIFIER |
| `docs/api.md` | Contrat d'API et intégration frontend |
| `docs/security.md` | Hiérarchie des clés, authentification, RBAC, TLS, mode dégradé |
| `docs/security-tests.md` | Matrice STRIDE et tests de sécurité |
| `docs/data.md` | Jeux de données, licences, limites méthodologiques |
| `docs/evaluation.md` | Évaluation finale (protocole, résultats, limites) |
| `docs/eval_freeze.md` | Gel des paramètres avant TEST |
| `docs/fusion.md` | Fusion et décision multimodale |
| `docs/face_pipeline.md` | Pipeline visage et paramètres |
| `docs/fingerprint.md` | Mesures T09 sur empreintes |
| `docs/fingerprint-spike.md` | Spike T03 : minuties vs SIFT/RANSAC |
| `docs/decisions.md` | Journal des décisions d'équipe |
| `docs/PROJECT_CONTEXT.md` | Contexte technique et organisationnel du projet |
| `eval/README.md` | Procédure d'évaluation biométrique |
| Trois PDF `docs/Document …pdf` | Cahier des charges, planning/Gantt, justification du cas d'usage (documents du professeur) |

---

## 15. Équipe et organisation du travail

### Équipe

| Membre | Rôle principal | Rôle secondaire |
|---|---|---|
| M1 | Sécurité & socle | Frontend : login et défi-réponse |
| M2 | Visage & API | Validation d'entrées |
| M3 | Empreintes & fusion | Évaluation biométrique |
| M4 | Frontend & conformité | Journal d'audit |

Projet réalisé au sein du module **Biométrie et Confiance Numérique**, ENSET Mohammedia.

### Organisation du développement

- **Versionnement** : Git et GitHub, branches de fonctionnalités (`feat/Txx-…`, `fix/…`, `docs/…`, `test/…`), Pull Requests relues.
- **Commits** : convention `type(scope): description` en anglais, avec identifiant de tâche `Txx`.
- **Intégration continue** : GitHub Actions (`.github/workflows/ci.yml`) exécute Ruff et pytest sur le backend ; Bandit est exécuté en mode non bloquant. Le frontend n'est pas encore testé en CI.
- **Conteneurisation** : Docker Compose.
- **Dépendances** : versions épinglées dans `requirements.txt` et `package-lock.json`.
- **Protection des données** : aucun secret, certificat privé ou dataset biométrique ne doit être versionné.

---

## 16. Limites connues

Ces points sont documentés honnêtement pour la remise ; ils relèvent de la V1 et ne sont pas corrigés dans ce README.

1. **Pas de liveness / anti-spoofing.**
2. **Mode dégradé non appliqué côté serveur** : `require_not_degraded` n'a aucun effet ; le frontend masque seulement certaines actions.
3. **Enrôlement de l'empreinte depuis l'interface** : la page Enroll permet de choisir une empreinte, mais le client API (`frontend/src/api/subjects.js`) n'envoie que le visage et le libellé. Le ré-enrôlement transmet bien l'empreinte.
4. **Identités chiffrées non consultables** : `identity_map` est écrite et supprimée, sans route de lecture.
5. **Évaluation limitée** : 4 échantillons TEST valides (2 sujets, 3 paires genuines, 3 imposteurs), pas d'identification 1:N TEST, pas d'analyse de biais (métadonnées absentes), pas d'intervalles de confiance exploitables.
6. **Performance et seuils non validés** : calibration sur 78 paires DEV, `delta` provisoire, zone REVIEW quasi vide.
7. **Empreinte** : taux d'acceptation très faible du contrôle qualité, extraction lente (~4 s/image), performances expérimentales.
8. **Docker** : image backend sans dépendances visage ; certificats et clés à générer manuellement.
9. **Dépendances d'évaluation** nécessaires à la totalité des tests backend, non installées par `requirements-dev.txt`.
10. **Sensibilité des SHA-256 de configuration aux fins de ligne** (CRLF/LF).
11. **Scripts `gen_dev_keys.py` et `create_admin.py` non portables tels quels sous Windows** (encodage cp1252).
12. **Version de Python contradictoire dans la documentation d'origine** (3.11 vs 3.14) : ce README retient 3.11 comme référence CI/Docker tout en signalant que 3.14.4 a été testée.
13. **Pas de fichier `LICENSE`** à ce jour.
14. **Un chemin local de développeur** subsiste dans `docs/evidence/pytest_security.txt`.

---

**Projet académique — ENSET Mohammedia**

**Module : Biométrie et Confiance Numérique**

**Version : V1 — Prototype expérimental**

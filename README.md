# Plateforme biométrique multimodale de confiance numérique

Prototype académique réalisé dans le cadre du module **Biométrie et Confiance Numérique** à l'**ENSET Mohammedia – Université Hassan II de Casablanca** (V1).

> **Avertissement — Usage strictement académique :**
> Ce projet est un **prototype expérimental** destiné uniquement à la démonstration pédagogique. Il **n'est pas** conçu pour un déploiement opérationnel, ne se substitue à aucune autorité d'identification et **ne revendique aucune conformité juridique** (notamment vis-à-vis de la loi marocaine n° 09-08 — voir [`docs/data.md`](docs/data.md) et [`docs/PROJECT_CONTEXT.md`](docs/PROJECT_CONTEXT.md)). **Aucune donnée biométrique de personnes ou victimes réelles** ne doit être versée dans le dépôt ni saisie en dehors des jeux publics de recherche stockés localement.

---

## 1. Présentation du projet

La plateforme implémente une chaîne d'accès biométrique multimodal sécurisée à un registre fictif d'identification de victimes de catastrophes naturelles :

- **Visage** (`backend/app/biometrics/face/`) : contrôle qualité, détection + embedding ArcFace 512-d via InsightFace (`buffalo_l`, ONNX Runtime CPU), similarité cosinus.
- **Empreinte digitale** (`backend/app/biometrics/fingerprint/`) : contrôle qualité et appariement (option de repli **SIFT + RANSAC** retenue après réévaluation sur le jeu `dev` — voir [`docs/decisions.md`](docs/decisions.md) et [`docs/fingerprint-spike.md`](docs/fingerprint-spike.md)).
- **Fusion et décision** (`backend/app/biometrics/fusion/`, `backend/app/decision/`) : normalisation min-max, somme pondérée, décision à 3 zones (`ACCEPT` / `REVIEW` / `REJECT`), drapeau d'ambiguïté en 1:N, **validation humaine obligatoire** (`POST /decisions/{decision_id}/validate`).
- **Chaîne de confiance numérique** :
  - Authentification opérateur en 2 étapes : mot de passe (**Argon2id**) + **TOTP** (`pyotp`), jetons JWT (`pre_token` 5 min, `access_token` 15 min, `refresh_token` 8 h rotatif).
  - Preuve cryptographique par requête sensible : défi serveur à usage unique (`GET /auth/challenge`, TTL 60 s) signé en **ECDSA P-256** via WebCrypto (clé privée non exportable côté navigateur), protection anti-rejeu (horodatage ±60 s, consommation atomique du nonce).
  - Contrôle d'accès par rôle (**RBAC**) centralisé (`ADMIN`, `ENROLLER`, `IDENTIFIER`, `AUDITOR`), refus par défaut.
  - Chiffrement enveloppe au repos : **AES-256-GCM** (DEK par gabarit enveloppée par KEK), pseudonymisation **HMAC-SHA256**, séparation de la table `identity_map`.
  - Intégrité des décisions signées par **HMAC-SHA256** (`DECISION_KEY_PATH`).
  - Journal d'audit append-only chaîné par **SHA-256** avec vérificateur (`GET /audit/verify`).
  - Reverse proxy **Caddy** TLS 1.2/1.3 avec redirection HTTP → HTTPS (308) et en-têtes de sécurité (`HSTS`, `CSP`, `X-Content-Type-Options`, `Referrer-Policy`, `Permissions-Policy`, suppression de `Server`).

**Limites connues de la V1 :**
- **Pas de liveness / anti-spoofing** (détection de présentation reportée en V2).
- **Mode dégradé simplifié** (`degraded = False` par défaut dans les jetons JWT, voir [`docs/security.md`](docs/security.md)).
- **Clés locales** dans `secrets/dev/` (pas de coffre-fort de clés/HSM en V1).
- **Évaluation sur sujets chimériques** avec très faible effectif valide sur `test` (4 échantillons / 2 sujets, 116 exclus sur 120 — voir [`docs/evaluation.md`](docs/evaluation.md)).
- **Image Docker backend** : `docker compose` construit l'image avec `INSTALL_FACE=true` (InsightFace/ONNX Runtime inclus) ; les poids du modèle se téléchargent au premier usage et sont conservés dans le volume `insightface_models`.

---

## 2. Prérequis

| Outil | Version vérifiée / cible | Rôle |
|---|---|---|
| Git | ≥ 2.40 | Clonage et gestion de branches |
| Python | 3.11 (CI / Docker) ; 3.14.4 testé localement | Backend FastAPI et scripts `eval/` |
| Node.js / npm | 22 (Docker `node:22-alpine`) ; Node 24.16.0 et npm 11.15.0 testés localement | Frontend React / Vite |
| Docker & Docker Compose | Compose v2 | Stack complète (Caddy + backend + frontend) |
| `mkcert` | Récent (ou OpenSSL en repli) | Certificats TLS locaux pour `localhost` |
| OpenSSL / `curl` | Repli sans mkcert ; vérification TLS | Génération des certificats, `scripts/check_tls.sh` |

Dépendances principales épinglées :
- Backend (`backend/requirements.txt`) : `fastapi==0.165.1`, `uvicorn[standard]==0.55.0`, `pydantic-settings==2.16.4`, `sqlalchemy==2.1.9`, `cryptography==51.0.1`, `numpy==2.4.6`, `opencv-python==5.1.0.95`, `Pillow==13.0.0`, `fingerprint-enhancer==0.0.14`, `argon2-cffi==25.1.0`, `pyotp==2.12.4`, `PyJWT==2.15.1`, `slowapi==0.1.10`, `python-multipart==0.0.34`.
- Dev/tests (`backend/requirements-dev.txt`) : `pytest==9.2.0`, `pytest-cov==7.1.0`, `httpx==0.29.0`, `ruff==0.17.6`, `bandit==1.9.4`, `pip-audit==2.10.1`.
- Visage (`backend/requirements-face.txt`, non inclus dans la CI légère) : `insightface==2.1`, `onnxruntime==1.32.0`.
- Évaluation (`eval/requirements-eval.txt`) : `numpy==2.4.6`, `pandas==3.1.0`, `matplotlib==3.11.2`, `scikit-learn==1.9.1`.
- Frontend (`frontend/package.json`) : `react==18.3.1`, `react-dom==18.3.1`, `react-router-dom==6.30.6`, `vite==8.4.1`, `vitest==5.1.2`, `eslint==9.39.5`.

---

## 3. Installation avec Docker Compose (recommandé pour la démo TLS)

Toutes les commandes s'exécutent depuis la racine du dépôt.

### 3.1 Fichier `.env`

```bash
# Linux / macOS / Git Bash
cp .env.example .env

# Windows PowerShell
Copy-Item .env.example .env
```

`.env.example` définit `ALLOWED_ORIGINS=["http://localhost:5173"]` au format JSON attendu par `pydantic-settings` ; utiliser `["https://localhost:8443"]` pour l'accès via Docker/Caddy.

### 3.2 Génération des clés cryptographiques locales

```bash
python scripts/gen_dev_keys.py
```

Cela crée 4 clés aléatoires distinctes de 256 bits (`chmod 600`) dans `secrets/dev/` (ignoré par Git) : `kek.key`, `jwt.key`, `pseudo.key`, `decision.key`. Les clés existantes ne sont pas écrasées.

### 3.3 Génération des certificats TLS locaux (`mkcert`)

```bash
# Installer l'autorité locale mkcert une première fois
mkcert -install

# Générer certs/localhost.pem et certs/localhost-key.pem
bash scripts/gen_certs.sh
```

Sous Windows PowerShell sans Bash :

```powershell
New-Item -ItemType Directory -Force -Path certs | Out-Null
mkcert -cert-file certs/localhost.pem -key-file certs/localhost-key.pem localhost 127.0.0.1 ::1
```

Sans mkcert, générer un certificat auto-signé avec OpenSSL (le navigateur affichera un avertissement) :

```bash
MSYS_NO_PATHCONV=1 openssl req -x509 -newkey rsa:2048 -sha256 -days 365 -nodes \
  -keyout certs/localhost-key.pem -out certs/localhost.pem \
  -subj "/CN=localhost" -addext "subjectAltName=DNS:localhost,IP:127.0.0.1"
```

### 3.4 Lancement de la stack

```bash
# Build complet : docker-compose.yml passe INSTALL_FACE=true (InsightFace + ONNX Runtime)
docker compose up -d --build
```

Services exposés :
- **Frontend HTTPS :** `https://localhost:8443` (Caddy → `frontend:5173`)
- **API HTTPS (via proxy) :** `https://localhost:8443/api` (Caddy → `backend:8000`, aucun port backend publié directement)
- **Spécification OpenAPI :** `https://localhost:8443/api/openapi.json` (et `/api/docs` hors `production`)
- **HTTP (redirection 308 → HTTPS) :** `http://localhost:8080`

Vérifier que l'API répond :

```bash
curl -k https://localhost:8443/api/health
# Attendu : {"status":"ok"}
```

(Sans `-k` si `mkcert -install` est actif dans le magasin de confiance.)

### 3.5 Création du premier administrateur

Le dossier `scripts/` n'étant pas monté dans le conteneur `backend`, exécuter `scripts/create_admin.py` **depuis l'hôte** (avec l'environnement virtuel backend actif) en pointant `DATABASE_URL` vers la base partagée `./backend/data/biometric.db` :

```bash
# Linux / macOS
DATABASE_URL=sqlite:///backend/data/biometric.db \
  KEK_PATH=secrets/dev/kek.key \
  JWT_SECRET_PATH=secrets/dev/jwt.key \
  PSEUDO_KEY_PATH=secrets/dev/pseudo.key \
  DECISION_KEY_PATH=secrets/dev/decision.key \
  python scripts/create_admin.py admin 'MotDePasseRobuste123!'

# PowerShell
$env:DATABASE_URL = "sqlite:///backend/data/biometric.db"
$env:KEK_PATH = "secrets/dev/kek.key"
$env:JWT_SECRET_PATH = "secrets/dev/jwt.key"
$env:PSEUDO_KEY_PATH = "secrets/dev/pseudo.key"
$env:DECISION_KEY_PATH = "secrets/dev/decision.key"
.\backend\.venv\Scripts\python.exe scripts\create_admin.py admin "MotDePasseRobuste123!"
```

La politique de mot de passe impose **12 à 128 caractères**. Le script affiche **une seule fois** le `totp_secret` et l'URI `otpauth://`. Pour générer un code TOTP en ligne de commande :

```bash
python -c "import pyotp; print(pyotp.TOTP('<TOTP_SECRET>').now())"
```

### 3.6 Activation de la clé de signature et données de démo

1. Ouvrir `https://localhost:8443` et se connecter avec le compte `ADMIN` (mot de passe + TOTP).
2. Sur le tableau de bord, cliquer sur **Activer ma clé** (génère une paire ECDSA P-256 non exportable dans le navigateur et enregistre la clé publique via `POST /operators/{id}/pubkey`).
3. Suivre le scénario de démo (§7) pour créer `ENROLLER`, `IDENTIFIER` et `AUDITOR` et tester la chaîne complète avec vos images de test locales (ex. issues de `DATA_DIR`).

### 3.7 Arrêt, base de données et réinitialisation

**Arrêt :**

```bash
docker compose down          # arrête et supprime conteneurs et réseaux
docker compose down -v       # ⚠️ supprime aussi les volumes (cache du modèle visage, données Caddy)
# En local sans Docker : Ctrl+C dans les terminaux uvicorn et Vite
```

**Base de données :** SQLite dans `backend/data/biometric.db`, créée automatiquement au premier démarrage avec ses 8 tables. Aucune migration (pas d'Alembic) n'est fournie : un changement de schéma exige de recréer la base.

**Réinitialisation complète (⚠️ destructif) :**

```bash
docker compose down -v
rm -f backend/data/biometric.db*        # PowerShell : Remove-Item backend/data/biometric.db*
rm -rf secrets/dev certs                # les gabarits chiffrés avec l'ancienne KEK deviennent illisibles
python scripts/gen_dev_keys.py
bash scripts/gen_certs.sh
docker compose up -d --build
```

---

## 4. Installation sans Docker (développement local)

### 4.1 Backend (FastAPI)

```bash
# Linux / macOS
python3 -m venv backend/.venv
source backend/.venv/bin/activate
pip install -r backend/requirements.txt -r backend/requirements-dev.txt

# Installer le modèle visage (lourd, ~280 Mo pour les poids)
pip install -r backend/requirements-face.txt
python scripts/download_models.py --root ~/.insightface
```

```powershell
# Windows PowerShell
python -m venv backend\.venv
.\backend\.venv\Scripts\Activate.ps1
python -m pip install -r backend\requirements.txt -r backend\requirements-dev.txt

# Optionnel : module visage complet + téléchargement des poids vérifiés par SHA-256
python -m pip install -r backend\requirements-face.txt
python scripts\download_models.py
```

Préparer `.env` (avec `ALLOWED_ORIGINS=["http://localhost:5173"]`), générer les clés (`python scripts/gen_dev_keys.py`) et créer l'administrateur (`python scripts/create_admin.py admin '<mot de passe>'`), puis lancer :

```bash
uvicorn app.main:app --app-dir backend --reload --reload-dir backend --port 8000
```

Contrôle rapide : `curl -s http://127.0.0.1:8000/health` → `{"status":"ok"}`. Documentation interactive : `http://127.0.0.1:8000/docs`.

La base SQLite `backend/data/biometric.db` est créée automatiquement au premier démarrage (8 tables, pas de migrations) ; voir §3.7 pour l'arrêt et la réinitialisation.

### 4.2 Frontend (React / Vite)

Dans un second terminal :

```bash
cd frontend
npm ci
npm run dev
```

*(Sous Windows PowerShell si la politique d'exécution bloque `npm.ps1`, utiliser `npm.cmd ci` et `npm.cmd run dev`.)*

Par défaut, l'interface est accessible sur `http://localhost:5173`. Pour pointer vers l'API locale hors proxy, configurer `VITE_API_URL=http://127.0.0.1:8000` (sans activer `VITE_MOCK` hors maquette).

---

## 5. Préparation des données (`DATA_DIR`)

Les jeux de données **ne sont jamais versionnés dans Git**. Voir [`docs/data.md`](docs/data.md) pour les sources, licences et limites méthodologiques.

1. Télécharger localement :
   - **Visage — LFW (`lfw_funneled`)** : <https://www.kaggle.com/datasets/jessicali9530/lfw-dataset>
   - **Empreintes — FVC2000 / FVC2002 / FVC2004 Set B (`DB1_B..DB3_B`)** : <http://bias.csr.unibo.it/fvc2000/>, <http://bias.csr.unibo.it/fvc2002/>, <http://bias.csr.unibo.it/fvc2004/>
2. Placer les archives extraites dans un dossier local (ex. `./datasets` ou un chemin externe) et définir `DATA_DIR` dans `.env` ou en variable d'environnement (`DATA_DIR` environnement est prioritaire sur `.env` ; un chemin relatif y est résolu par rapport à la racine du dépôt).
3. Installer les dépendances d'évaluation :
   ```bash
   python -m pip install -r eval/requirements-eval.txt
   ```
4. Inspecter et générer le manifeste local `eval/subjects.csv` (ignoré par Git, 60 sujets chimériques : 30 `dev` / 30 `test`, graine `42`) :
   ```bash
   python -m eval.prepare_dataset --data-dir ./datasets
   ```
   *(Pour l'option CLI `--data-dir`, un chemin relatif est résolu par rapport au répertoire courant. Seul le modèle fictif `eval/subjects.example.csv` est versionné.)*

---

## 6. Tests, qualité, sécurité et évaluation

Pour le détail complet (stratégie, couverture mesurée, preuves, correspondance exigences ↔ tests), consulter [`docs/tests.md`](docs/tests.md).

### 6.1 Tests et lint backend

```bash
cd backend
ruff check app
bandit -q -r app -ll
pip-audit -r requirements.txt
pytest -q --cov=app
```

Tests du vrai modèle visage (après installation de `requirements-face.txt` et téléchargement des poids) :

```bash
FACE_MODEL_TESTS=1 pytest -q tests/biometrics/test_face_embedder.py
```

*(Les tests `backend/tests/biometrics/test_eval_*.py` importent `matplotlib` ; installer aussi `eval/requirements-eval.txt` dans le même venv comme le fait la CI.)*

### 6.2 Tests et build frontend

```bash
cd frontend
npm test        # ou npm.cmd test sous PowerShell
npm run lint
npm run build
```

*(Le Dockerfile frontend échoue volontairement le build si la chaîne `MOCK_ROUTE_NOT_FOUND` subsiste dans le bundle de production.)*

### 6.3 Test de fumée bout en bout & vérifications TLS

```bash
# Vérification TLS, redirection HTTP->HTTPS, en-têtes de sécurité et refus TLS 1.1
bash scripts/check_tls.sh

# Smoke test E2E (uniquement sur base de test dédiée — voir docs/api.md)
python scripts/smoke_e2e.py --ca-bundle certs/localhost.pem --confirm-test-data-changes
```

### 6.4 Évaluation biométrique reproductible (`eval/`)

```bash
# Pipeline DEV (scores, réglage de fusion, calibration des seuils, courbes, identification)
python -m eval.run_all --split dev

# Évaluation finale TEST figée (refuse de tourner sans --frozen sur test)
python -m eval.run_all --split test --frozen

# Régénération du résumé consolidé et de docs/evaluation.md
python -m eval.build_summary --test-dir eval/results/test --summary eval/results/test/summary.json --evaluation docs/evaluation.md
```

Les paramètres figés (`backend/config/fusion.json`, `backend/config/thresholds.json`) et leurs empreintes SHA-256 sont consignés dans [`docs/eval_freeze.md`](docs/eval_freeze.md). Voir [`eval/README.md`](eval/README.md) pour les commandes individuelles (`compare_modalities`, `robustness`, `bias`, `single_modality_attack`, `api_consistency`).

---

## 7. Scénario de démo (bout en bout)

Scénario cible (détaillé aussi dans [`docs/verification.md`](docs/verification.md) et [`docs/integration_checklist.md`](docs/integration_checklist.md)) :

1. **Connexion `ADMIN` (2 étapes)** : mot de passe + TOTP → **Activer ma clé** sur le tableau de bord.
2. **Création des opérateurs** (page *Administration*) : créer `enroller` (`ENROLLER`), `identifier` (`IDENTIFIER`), `auditor` (`AUDITOR`). Noter chaque `totp_secret` affiché une seule fois.
3. **Activation des clés (flux en 2 temps pour `IDENTIFIER`)** :
   - `ENROLLER` se connecte et clique sur **Activer ma clé** (autorisé à enregistrer sa propre clé).
   - `IDENTIFIER` se connecte, clique sur **Activer ma clé** et copie sa **clé publique** affichée (la clé privée reste non exportable dans le navigateur).
   - `ADMIN` va dans *Administration* → « Enregistrer la clé publique d'un opérateur », choisit `identifier` et colle la clé publique.
   - `AUDITOR` ne signe aucune écriture et n'a pas besoin de clé.
4. **Enrôlement (`ENROLLER`)** : page *Enrôlement*, déposer un visage et/ou une empreinte → pseudonyme retourné, versions créées, qualité visage affichée (jamais de vecteur ni de nom). Optionnel : mettre à jour via *Dossiers* → nouvelle version (`v2`, `v1` archivée).
5. **Vérification 1:1 (`IDENTIFIER`)** : saisir le pseudonyme + une autre photo de la même personne (puis d'une autre personne) → scores par modalité + score fusionné + badge `ACCEPT` / `REVIEW` / `REJECT` + **validation humaine** (`CONFIRMED` / `REJECTED`).
6. **Identification 1:N (`IDENTIFIER`)** : soumettre une sonde → candidats classés (`top_k`), indicateur d'ambiguïté si marge < `delta`, **une décision signée par candidat** validable individuellement.
7. **Révocation & suppression (`ADMIN`)** : révoquer le sujet (`POST /subjects/{pseudonym}/revoke`), vérifier qu'une nouvelle vérification est refusée (`404`), puis effacer cryptographiquement (`DELETE /subjects/{pseudonym}`).
8. **Refus du rejeu** : renvoyer la même requête signée avec les mêmes en-têtes `X-Challenge-*` → refus `409 Conflict` (nonce déjà consommé).
9. **Audit (`AUDITOR`)** : page *Audit*, filtrer/paginer les opérations 1 à 8, puis cliquer sur **Vérifier la chaîne** → `Chaîne valide (OK)`.

---

## 8. Structure du dépôt

```text
biometrie-victimes/
├── .github/workflows/ci.yml      # CI GitHub Actions (ruff, bandit, pytest)
├── backend/
│   ├── app/
│   │   ├── api/                  # routes FastAPI, schémas Pydantic, validation uploads, erreurs biométriques
│   │   ├── audit/                # modèle append-only audit_log, assainissement, chaîne SHA-256, vérificateur
│   │   ├── biometrics/           # face/ (InsightFace), fingerprint/ (SIFT+RANSAC), fusion/ (min-max + pondération)
│   │   ├── core/                 # config, clés, AEAD, DB, erreurs, logging masqué, rate limiting, audit_port
│   │   ├── decision/             # seuils, zones ACCEPT/REVIEW/REJECT, classement 1:N, intégrité HMAC
│   │   ├── security/             # Argon2id, TOTP, JWT, RBAC, défi ECDSA P-256, anti-rejeu, politique routes
│   │   ├── services/             # matching 1:1 / 1:N en mémoire, persistance des décisions signées
│   │   └── storage/              # modèles ORM, chiffrement enveloppe AES-256-GCM, pseudonymisation HMAC
│   ├── config/                   # fusion.json et thresholds.json (figés T21.1)
│   ├── spikes/                   # spikes initiaux visage (T02) et empreintes (T03)
│   ├── tests/                    # unit/ (incl. audit/), integration/, security/, biometrics/, decision/
│   ├── Dockerfile                # build léger par défaut ; --build-arg INSTALL_FACE=true pour InsightFace
│   ├── pyproject.toml            # config pytest, ruff, bandit
│   └── requirements*.txt         # requirements.txt, requirements-dev.txt, requirements-face.txt
├── frontend/
│   ├── src/
│   │   ├── api/                  # client HTTP/WebCrypto, contrats par ressource, mode mock (désactivé en prod)
│   │   ├── components/           # Layout, ProtectedRoute, KeyActivation, ImagePicker, ErrorBanner, ZoneBadge
│   │   ├── crypto/               # génération ECDSA P-256, IndexedDB, signature P1363
│   │   ├── pages/                # Login, Dashboard, Enroll, Subjects, Verify, Identify, Admin, Audit
│   │   └── state/                # session en mémoire (jamais dans localStorage)
│   ├── Dockerfile                # build multi-étapes Vite -> Nginx (avec garde anti-mock)
│   └── package.json
├── eval/                         # scripts d'évaluation reproductible (aucun dataset versionné)
│   └── results/                  # résultats agrégés figés (scores_*.csv ignorés par Git)
├── proxy/Caddyfile               # reverse proxy TLS, redirection HTTP->HTTPS, en-têtes de sécurité
├── scripts/                      # gen_dev_keys.py, gen_certs.sh, create_admin.py, download_models.py, smoke_e2e.py, check_tls.sh
├── docs/                         # documentation technique, rapports d'évaluation et preuves (evidence/)
├── docker-compose.yml            # orchestration backend + frontend + caddy
├── .env.example                  # modèle de variables d'environnement (sans secret)
└── README.md
```

---

## 9. Index de la documentation

| Document | Contenu |
|---|---|
| [`docs/PROJECT_CONTEXT.md`](docs/PROJECT_CONTEXT.md) | Cadre projet, règles de sécurité, matrice RBAC cible, convention Git |
| [`docs/api.md`](docs/api.md) | Contrat REST harmonisé avec M2, en-têtes de défi ECDSA, erreurs biométriques, smoke test |
| [`docs/security.md`](docs/security.md) | Hiérarchie des clés, Argon2id/TOTP/JWT, RBAC, défi-réponse, TLS, mode dégradé V1 |
| [`docs/security-tests.md`](docs/security-tests.md) | Matrice STRIDE et synthèse des tests de sécurité (T19) |
| [`docs/tests.md`](docs/tests.md) | Stratégie de test, commandes, couverture mesurée, index des preuves, correspondance test → exigence |
| [`docs/face_pipeline.md`](docs/face_pipeline.md) | Pipeline visage T08, contrat d'API, paramètres et limites |
| [`docs/T02_spike_face.md`](docs/T02_spike_face.md) | Rapport du spike visage InsightFace (T02) |
| [`docs/fingerprint.md`](docs/fingerprint.md) | Module empreintes T09 et mesures exploratoires T09.10 |
| [`docs/fingerprint-spike.md`](docs/fingerprint-spike.md) | Spike empreintes T03 (minuties vs repli SIFT + RANSAC) |
| [`docs/fusion.md`](docs/fusion.md) | Formules de fusion, zones de décision, vérification 1:1 / 1:N, contrat d'audit |
| [`docs/verify_identify.md`](docs/verify_identify.md) | Détails des endpoints `/subjects`, `/verify`, `/identify` et `/decisions/{id}/validate` (T15) |
| [`docs/data.md`](docs/data.md) | Sources LFW / FVC Set B, conditions d'usage, gestion `DATA_DIR` et limites des données |
| [`docs/eval_freeze.md`](docs/eval_freeze.md) | Décision de gel T21.1 et empreintes SHA-256 des configs figées |
| [`docs/evaluation.md`](docs/evaluation.md) | Rapport final d'évaluation biométrique généré depuis `eval/results/test/summary.json` (T21) |
| [`docs/T21_execution_report.md`](docs/T21_execution_report.md) | Rapport d'exécution détaillé de T21 |
| [`docs/T21_oral_preparation.md`](docs/T21_oral_preparation.md) | Guide de préparation à l'oral pour la partie évaluation (T21) |
| [`docs/integration_checklist.md`](docs/integration_checklist.md) | Checklist manuelle d'intégration T20 et captures dans `docs/evidence/integration/` |
| [`docs/verification.md`](docs/verification.md) | Aide-mémoire de vérification manuelle avant démo (T24) |
| [`docs/decisions.md`](docs/decisions.md) | Journal des décisions d'équipe (ADR) |
| [`docs/team.md`](docs/team.md) | Répartition des rôles (M1 à M4) |
| [`eval/README.md`](eval/README.md) | Guide d'exécution détaillé du pipeline d'évaluation |

---

## 10. Dépannage

| Symptôme | Cause probable et solution |
|---|---|
| `error parsing value for field "allowed_origins"` au démarrage | `pydantic-settings` attend un tableau **JSON** : mettre `ALLOWED_ORIGINS=["https://localhost:8443"]` (ou `["http://localhost:5173"]` hors Docker) dans `.env`. |
| `ModuleNotFoundError: No module named 'PIL'` (ou `pytest-cov` / `matplotlib` absent) | L'environnement virtuel n'est pas aligné sur la CI : lancer `pip install -r backend/requirements.txt -r backend/requirements-dev.txt -r eval/requirements-eval.txt`. |
| `503 Service temporairement indisponible` à l'enrôlement / matching visage | Poids InsightFace absents ou dépendances `insightface`/`onnxruntime` non installées. En Docker, reconstruire avec `docker compose build --build-arg INSTALL_FACE=true` ; en local, installer `requirements-face.txt` et lancer `python scripts/download_models.py`. |
| `401 En-têtes de défi manquants` ou `Aucune clé publique enregistrée` | L'opérateur n'a pas activé sa clé ECDSA sur le tableau de bord, ou pour `IDENTIFIER`, l'`ADMIN` n'a pas encore collé la clé publique dans *Administration*. |
| `409` sur une écriture ou validation | Rejeu de nonce (`X-Challenge-Nonce` déjà consommé), décision déjà validée/altérée (HMAC invalide), ou suppression d'un sujet non révoqué. |
| `422 acquisition_failed` avec `FP_LOW_CONTRAST` | Limite connue du contrôle qualité empreintes (rejette 114/120 empreintes `test` FVC Set B, voir [`docs/evaluation.md`](docs/evaluation.md)). Tester avec une image empreinte plus contrastée ou utiliser le visage seul. |
| `429 Too Many Requests` sur `/auth/login` ou `/auth/totp` | Limitation `slowapi` (10 req/min/IP) atteinte. Attendre une minute avant de réessayer. |
| `npm : File ... npm.ps1 cannot be loaded` (Windows PowerShell) | Politique d'exécution PowerShell restrictive. Utiliser `npm.cmd` (ex. `npm.cmd test`, `npm.cmd run dev`). |
| Avertissement certificat HTTPS dans le navigateur | L'autorité locale `mkcert` n'est pas installée : exécuter `mkcert -install`, régénérer `certs/` et redémarrer le navigateur. |
| `test_subjects` / `eval.run_all` refuse de tourner sur `test` | Garde-fou anti-fuite T21.1 : utiliser `python -m eval.run_all --split test --frozen`. `.gitattributes` impose `eol=lf` sur `backend/config/*.json` ; sur un clone Windows antérieur au correctif, relancer `git checkout -- backend/config/fusion.json backend/config/thresholds.json` (après suppression locale si besoin) pour restaurer les fins de ligne LF. |

---

## 11. Sécurité et avertissements légaux

- **Aucun secret ni dataset dans Git** : `.gitignore` exclut `.env`, `secrets/`, `certs/`, `*.key`, `*.pem`, `*.db`, `datasets/`, `eval/subjects.csv`, `eval/results/scores_*.csv`, `*.onnx`. Toujours vérifier `git diff --staged` avant un commit.
- **Usage académique exclusivement** : aucune donnée de personne ou victime réelle ne doit être traitée sans cadre légal et consentement écrit explicite.
- **Pas d'allégation de conformité** : les mécanismes techniques (minimisation, pseudonymisation, chiffrement, audit chaîné, validation humaine) s'inspirent des principes de protection des données ; toute conformité réglementaire (ex. loi n° 09-08, délibérations CNDP) nécessiterait une validation juridique formelle hors périmètre V1.
- **Équipe :** M1 (Sécurité & socle), M2 (Visage & API), M3 (Empreintes, fusion & évaluation), M4 (Frontend & conformité) — ENSET Mohammedia.

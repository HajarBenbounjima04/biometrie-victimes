# AUDIT DE CONFORMITÉ DU LIVRABLE

## Code source complet (backend + frontend) et documentation d'installation/exécution (README)

| Élément | Valeur |
|---|---|
| Dépôt audité | `biometrie-victimes` (`HajarBenbounjima04/biometrie-victimes`) |
| Branche / commit | `feat/T21-final-evaluation` / `d074511` (2026-12-19) |
| Livrable exigé par le professeur | « Code source complet (backend + frontend) & Documentation d'installation et d'exécution (README). » |
| Date de l'audit | 2026-12-19 |
| Nature de l'audit | Lecture seule sur le dépôt ; essai de reproduction dans une copie temporaire propre |
| Modification du dépôt d'origine | **Aucune** |

---

# 1. Résumé exécutif

**Verdict : NON CONFORME.** Le code source est complet et versionné (backend, frontend, tests, configuration, scripts), mais le `README.md` ne constitue **pas** une documentation d'installation et d'exécution : il ne contient aucune commande d'installation, de configuration, de démarrage ou de test. Une personne qui découvre le projet ne peut pas le lancer à partir du README seul.

Points établis par l'audit :

- **Code source : conforme.** 357 fichiers suivis, backend complet (`backend/app/` : 77 modules Python), frontend complet (`frontend/src/` : 50 fichiers ; pages, composants, crypto, API, état), tests des deux côtés, `requirements*.txt`, `package.json` + `package-lock.json`, configuration de fusion/décision, scripts, Dockerfiles et `docker-compose.yml`.
- **Archive propre : conforme.** `git archive HEAD` produit une archive de 4,9 Mo qui ne contient ni `.env`, ni `secrets/`, ni `certs/`, ni `datasets/`, ni `eval/cache/`, ni `node_modules/`, ni `.venv/`, ni base de données.
- **README : non conforme.** Sur la grille R01–R16 : 2 conformes (R01, R02), 1 partiellement conforme (R04), 13 non conformes (R03, R05–R16).
- **Reproduction pratique : partiellement validée.** Dans une copie propre issue de `git archive`, l'installation des dépendances backend et frontend réussit, le frontend se construit et se démarre (HTTP 200), le backend démarre et `/health` répond `{"status":"ok"}` après avoir corrigé deux blocages : `.env.example` invalide (`ALLOWED_ORIGINS` non JSON) et génération des clés plantant sous Windows (cp1252).
- **Sécurité de l'archive : conforme sous réserve.** Aucun fichier `.env`, clé privée, certificat, token ou donnée biométrique réelle n'est suivi par Git ; aucun n'a jamais été ajouté à l'historique. Un chemin local de développeur subsiste dans `docs/evidence/pytest_security.txt`. L'archive finale ne doit pas être un simple ZIP du dossier de travail (il inclurait `.env`, `datasets/` de 376 Mo, `eval/cache/`, `node_modules/`, `.venv/`, ainsi que les clés et certificats une fois générés).

La documentation nécessaire existe en grande partie dans `docs/verification.md`, mais elle n'est ni dans le README, ni référencée par lui (le README renvoie vers `Docs/`, alors que le dossier est `docs/`). Le code est prêt ; c'est la documentation d'installation et la configuration d'exemple qui ne sont pas au niveau exigé.

---

# 2. Inventaire du code source

## 2.1 Arborescence suivie (357 fichiers)

```
biometrie-victimes/
├── .editorconfig, .env.example, .gitattributes, .gitignore, README.md
├── docker-compose.yml
├── .github/            CI, CODEOWNERS, modèle de PR
├── backend/            (178 fichiers)
│   ├── app/            api/, audit/, biometrics/{face,fingerprint,fusion}/,
│   │                   core/, decision/, security/, services/, storage/, main.py
│   ├── config/         fusion.json, thresholds.json
│   ├── spikes/         face/ (inspection API), fingerprint/ (6 scripts + notes)
│   ├── tests/          unit/, integration/, security/, biometrics/
│   ├── Dockerfile, pyproject.toml,
│   │   requirements.txt, requirements-dev.txt, requirements-face.txt
├── frontend/           (59 fichiers : src/, package.json, package-lock.json,
│   │                   vite.config.js, eslint.config.js, nginx.conf, Dockerfile,
│   │                   .env.example, scripts/generate_webcrypto_vector.mjs)
├── eval/               (62 fichiers : scripts, tests, résultats TESТ agrégés,
│   │                   figures ; cache et manifeste non versionnés)
├── docs/               (35 fichiers : documentation, PDF du professeur, preuves)
├── scripts/            create_admin.py, download_models.py, gen_certs.sh,
│   │                   gen_dev_keys.py, smoke_e2e.py, check_tls.sh, test_caddy.sh
├── proxy/              Caddyfile
└── infra/certs/        .gitkeep
```

## 2.2 Backend

| Élément | Présent ? | Preuve |
|---|---|---|
| Code applicatif complet | **Oui** | `backend/app/` : `main.py` + api, audit, biometrics (face, fingerprint, fusion), core, decision, security, services, storage |
| Point d'entrée serveur | **Oui** | `backend/app/main.py` (`app = create_app()`) |
| Configuration d'exemple | **Oui** | `.env.example` racine, `backend/config/*.json` |
| Dépendances déclarées | **Oui, mais incomplètes** | `requirements.txt` (14 paquets), `requirements-face.txt` (InsightFace/ONNX), `requirements-dev.txt` |
| Initialisation de base | **Oui** | `backend/app/core/db.py::init_db`, appelée au démarrage (`main.py::lifespan`) |
| Migrations | **Aucune** | Pas d'Alembic ; schéma créé par `create_all` |
| Tests | **Oui** | `backend/tests/` : 75 fichiers, 511 tests collectés |
| Dockerfile | **Oui, incomplet pour le visage** | `backend/Dockerfile` n'installe que `requirements.txt`, sans `insightface`/`onnxruntime` |
| Scripts utiles | **Oui** | `scripts/create_admin.py`, `gen_dev_keys.py`, `download_models.py`, `smoke_e2e.py` |

## 2.3 Frontend

| Élément | Présent ? | Preuve |
|---|---|---|
| Code source complet | **Oui** | `frontend/src/` : `App.jsx`, `routes.jsx`, `main.jsx`, `pages/` (9 pages + 2), `components/`, `crypto/`, `api/`, `state/`, `styles.css` |
| Dépendances et verrouillage | **Oui** | `frontend/package.json` + `package-lock.json` (présents et synchronisés : `npm ci` a réussi) |
| Configuration Vite/ESLint | **Oui** | `vite.config.js`, `eslint.config.js` |
| Configuration d'exemple | **Oui** | `frontend/.env.example` (`VITE_API_URL`, `VITE_MOCK`) |
| Tests | **Oui** | 16 fichiers de test, 41 tests |
| Build de production | **Oui** | `npm run build` a réussi dans la copie propre (48 modules, `dist/`) |
| Dockerfile/nginx | **Oui** | `frontend/Dockerfile`, `frontend/nginx.conf` |

## 2.4 Fichiers nécessaires absents du dépôt à cause du `.gitignore`

| Fichier/dossier ignoré | Nécessaire ? | Procédure d'obtention | Documentée dans le README ? |
|---|---|---|---|
| `.env` | Oui pour le démarrage | Copier `.env.example` puis corriger `ALLOWED_ORIGINS` en JSON | **Non** (seulement `docs/verification.md`) |
| `secrets/dev/*.key` (4 clés) | Oui | `python scripts/gen_dev_keys.py` | **Non** |
| `certs/localhost.pem` et clé | Oui pour le proxy TLS Docker | `scripts/gen_certs.sh` (mkcert) | **Non** |
| Poids du modèle visage (`buffalo_l`, ~275 Mo) | Oui pour le visage | `python scripts/download_models.py` | **Non** |
| `datasets/` (LFW, FVC) | Oui pour l'évaluation seulement | Téléchargement externe, décrit dans `docs/data.md` | **Non** |
| `eval/subjects.csv` | Oui pour l'évaluation | `python -m eval.prepare_dataset` | **Non** |
| `eval/cache/` | Régénérable | Recalcul des scores | Non (documenté dans `eval/README.md`) |
| `backend/data/biometric.db` | Créé automatiquement | `init_db` au démarrage | **Non** |
| `frontend/dist/` | Généré | `npm run build` | **Non** |

**Conclusion 2.4** : aucun fichier indispensable n'est absent sans procédure d'obtention existante dans le dépôt (scripts/documentation), mais **le README ne documente aucune de ces procédures**. C'est précisément ce que le livrable demandé au professeur attend.

## 2.5 Fichiers sensibles ou inutiles présents localement (à NE PAS livrer)

Tous sont ignorés par Git (vérifié par `git check-ignore`) :

| Élément local | Nature | Taille / remarque |
|---|---|---|
| `.env` | Configuration locale avec valeurs | Doit rester hors archive |
| `secrets/` | Clés cryptographiques de développement | Dossier **vide dans l'état audité** ; à générer pour exécuter, puis hors archive |
| `certs/` | Certificats et clé privée TLS locales | Dossier **vide dans l'état audité** ; à générer pour le proxy TLS, puis hors archive |
| `datasets/` | Données biométriques réelles (LFW, FVC) | 376 Mo |
| `eval/cache/` | Gabarits biométriques dérivés | 2 Mo |
| `eval/subjects.csv` | Manifeste réel avec chemins LFW identifiants | Hors archive |
| `backend/data/biometric.db` | Base locale (vide dans l'état audité) | Hors archive |
| `frontend/node_modules/`, `backend/.venv/` | Dépendances installées | Volumineux |
| `backend/.pytest_cache/`, `.ruff_cache/`, `.coverage` | Caches | Inutiles |
| `M3_Files/` | Documents de planification locaux | Non versionnés |
| `frontend/dist/` | Build local | Régénérable |

---

# 3. Audit du README

Le `README.md` (167 lignes) est un document de présentation : contexte, architecture, stack, arborescence cible, sécurité, évaluation, organisation, gestion de projet, documentation. Il ne contient **aucune commande** d'installation ou d'exécution.

| ID | Élément attendu | Statut | Justification précise |
|---|---|---|---|
| R01 | Présentation du projet | **Conforme** | §1 décrit l'objectif (plateforme multimodale visage + empreinte pour victimes de catastrophes au Maroc) et les fonctionnalités (authentification, 1:1, 1:N, fusion, traçabilité). |
| R02 | Architecture | **Conforme** | §2 décrit le monolithe modulaire et les 5 modules backend ; §3 fournit une arborescence « cible » avec la mention explicite qu'elle ne reflète pas nécessairement l'état actuel. Réserve mineure : `Docs/` au lieu de `docs/` et `proxy/` absent de l'arborescence. |
| R03 | Prérequis | **Non conforme** | Aucune section prérequis : ni OS, ni Python, ni Node.js/npm, ni Docker, ni mkcert, ni git. La table §2 mentionne « Python 3.11 » et React, mais pas Node. |
| R04 | Versions | **Partiellement conforme** | Python 3.11 est cité dans la table de stack ; les versions des dépendances sont dites « épinglées dans requirements.txt » sans les lister ; aucune version Node/npm, aucune version Docker. Le README ne précise pas que `docs/PROJECT_CONTEXT.md` annonce Python 3.14. |
| R05 | Dépendances | **Non conforme** | Aucune commande `pip install`, aucun renvoi vers `requirements-dev.txt`, `requirements-face.txt` ou `eval/requirements-eval.txt`, aucun `npm install`. |
| R06 | Configuration | **Non conforme** | Aucune variable d'environnement, aucune mention de `.env.example`, ni de `secrets/`, ni de `ALLOWED_ORIGINS` (dont le format est piégeux). Seul `docs/PROJECT_CONTEXT.md` §13 en parle. |
| R07 | Base de données | **Non conforme** | Aucune explication sur l'initialisation (automatique via `init_db`) ni sur l'absence de migrations. |
| R08 | Installation backend | **Non conforme** | Aucune commande. Le venv, les dépendances, les clés et le modèle ne sont pas décrits. |
| R09 | Installation frontend | **Non conforme** | Aucune commande `npm install`/`npm ci`. |
| R10 | Démarrage | **Non conforme** | Aucune commande `uvicorn`, `npm run dev` ou `docker compose up`. |
| R11 | Accès à l'application | **Non conforme** | Aucune URL (frontend `http://localhost:5173`, API `http://127.0.0.1:8000`, proxy `https://localhost:8443`). |
| R12 | Tests | **Non conforme** | La table §2 cite « pytest, httpx, pytest-cov » comme technologies, mais aucune commande ni résultat attendu. |
| R13 | Arrêt | **Non conforme** | Aucune procédure d'arrêt. |
| R14 | Remise à zéro | **Non conforme** | Aucune procédure de réinitialisation (base, clés, cache, manifeste). |
| R15 | Données | **Non conforme** | §5 nomme LFW, SOCOFing et sujets chimériques, mais ne donne ni provenance, ni téléchargement, ni configuration `DATA_DIR`, ni licences. Ces informations existent dans `docs/data.md` et `eval/README.md`, non référencés par le README. |
| R16 | Dépannage | **Non conforme** | Aucune section dépannage. `docs/verification.md` §6 en contient un (visage 503, 401/403, `ALLOWED_ORIGINS`, `FP_LOW_CONTRAST`), mais le README ne le référence pas. |

**Synthèse README** : 2 conformes, 1 partiellement conforme, 13 non conformes.

**Remarque importante** : une documentation d'installation quasi complète existe dans `docs/verification.md` (préparation, contrôles, démarrage, parcours rôle par rôle, évaluation, dépannage). Elle n'est pas citée par le README, qui liste seulement 4 documents dans `Docs/` (casse incorrecte sur les systèmes sensibles à la casse). La correction la moins coûteuse est de déplacer ou de résumer ce contenu dans le README et de le référencer explicitement.

---

# 4. Vérification pratique

## 4.1 Méthode

Copie propre créée avec `git archive HEAD | tar -x` dans `C:/Users/hamza/AppData/Local/Temp/opencode/pfm_audit` : elle ne contient que les fichiers versionnés (aucun `.env`, `secrets/`, `certs/`, `datasets/`, `node_modules/`, `.venv/`, cache). Aucune opération n'a été effectuée sur le dépôt d'origine.

Environnement utilisé : Windows 11, Python 3.14.4 (seules 3.12 et 3.14 sont installées sur la machine d'audit ; la version 3.11 visée par le README n'est pas disponible), Node 24.16.0, npm 11.15.0, Docker 29.9.2.

## 4.2 Commandes testées et résultats observés

| # | Étape | Commande | Résultat | Statut |
|---|---|---|---|---|
| 1 | Récupération | `git archive HEAD \| tar -x -C <temp>` | Archive de 4,9 Mo extraite (README, backend, frontend, eval, docs, scripts, proxy, infra) | **Réussi** |
| 2 | Dépendances backend | `python -m venv .venv` puis `.venv/Scripts/python -m pip install -r backend/requirements-dev.txt` | Installation terminée ; imports `fastapi, sqlalchemy, cryptography, cv2, fingerprint_enhancer` OK | **Réussi** |
| 3 | Dépendances frontend | `npm ci` | 340 paquets installés | **Réussi** |
| 4 | Configuration | `cp .env.example .env` puis `from app.main import app` | **Échec** : `SettingsError: error parsing value for field "allowed_origins"` (la valeur de `.env.example` n'est pas du JSON). | **Échec reproduit** |
| 4bis | Configuration corrigée (copie seulement) | `ALLOWED_ORIGINS=["http://localhost:5180"]` puis `python scripts/gen_dev_keys.py` | Le script plante sous Windows : `UnicodeEncodeError: 'charmap' codec` (emoji, console cp1252). Avec `PYTHONIOENCODING=utf-8`, les 4 clés sont générées et l'application s'importe. | **Échec partiel / contourné** |
| 5 | Base de données | Démarrage du serveur (lifespan `init_db`) | `backend/data/biometric.db` créé avec 8 tables (`audit_log, decisions, identity_map, nonces, operators, revoked_tokens, subjects, templates`) | **Réussi** |
| 6 | Démarrage backend | `PYTHONPATH=backend .venv/Scripts/python -m uvicorn app.main:app --host 127.0.0.1 --port 8010` | Serveur démarré ; `GET /health` → `{"status":"ok"}` (200, vérifié deux fois) ; arrêt propre | **Réussi** |
| 7 | Démarrage frontend | `npm run dev -- --port 5180 --strictPort` | `GET /` → HTTP 200, page HTML React servie ; serveur arrêté après vérification | **Réussi** |
| 8 | Tests backend | `.venv/Scripts/python -m pytest -q` (depuis `backend`) | **4 erreurs de collecte** (`ModuleNotFoundError: matplotlib`) ; après `pip install -r eval/requirements-eval.txt` et normalisation LF des deux JSON de config : **506 passed, 1 skipped en 144,53 s** (le module du modèle visage est ignoré d'un bloc car `insightface` n'est pas installé dans la copie propre ; dans l'environnement de l'équipe, les 5 tests sont ignorés individuellement) | **Réussi après corrections** |
| 8bis | Cause des échecs intermédiaires | Analyse | Avec fins de ligne CRLF (produites par `git archive` sous Windows avec `core.autocrlf=true`), `eval/freeze_guard.py` rejette les configurations et **5 tests échouent**. En LF, 13/13 tests ciblés passent puis la suite complète passe. | **Cause identifiée** |
| 9 | Tests frontend | `npm test` | **41 passed** (16 fichiers), 116,37 s | **Réussi** |
| 10 | Lint / build frontend | `npm run lint`, `npm run build` | Lint sans erreur ; build réussi (48 modules, `dist/` ~204 kB JS) ; le mode mock est absent du bundle de production | **Réussi** |
| 11 | Accès application | `curl http://127.0.0.1:8010/health`, `curl http://127.0.0.1:5180/` | Backend 200 JSON, frontend 200 HTML | **Réussi** |
| 12 | Docker Compose | `docker compose config` | Syntaxe valide | **Validé (config seulement)** |
| 13 | Build/stack Docker | `docker compose up --build` | **Non exécuté** : build long et non nécessaire pour l'audit ; de plus une copie propre n'a ni `certs/` ni `secrets/`, exigés par `docker-compose.yml`, et `backend/Dockerfile` n'installe pas les dépendances visage. | **Non exécuté** |
| 14 | Certificats TLS | `scripts/gen_certs.sh` | **Non exécuté** : `mkcert` absent de la machine d'audit. | **Non exécuté** |
| 15 | Dépendances visage | `pip install -r backend/requirements-face.txt` | **Non exécuté** dans la copie propre : non nécessaire au démarrage ni aux tests (moteur visage simulé / tests ignorés) ; les poids (~275 Mo) se téléchargent séparément. L'environnement local de l'équipe a bien `insightface 2.1` et `onnxruntime 1.32.0`. | **Non exécuté** |

## 4.3 Synthèse de la reproductibilité

- Le code s'installe et s'exécute dans une copie propre **à condition** de corriger `.env.example` (CORS), de générer les clés avec un contournement d'encodage Windows, puis d'installer les dépendances d'évaluation pour la totalité des tests backend.
- Dans le dépôt d'origine, `secrets/` et `certs/` sont vides : le démarrage en mode normal et le proxy TLS exigent leur génération, que le README ne documente pas.
- Aucun de ces contournements n'est décrit dans le README. Deux le sont dans `docs/verification.md` (CORS JSON, dépendances d'évaluation), les plantages cp1252 ne sont documentés nulle part.
- Le frontend est reproductible tel quel (`npm ci`, `npm test`, `npm run lint`, `npm run build`).

---

# 5. Audit de sécurité

## 5.1 Ce qui est suivi par Git

| Vérification | Résultat |
|---|---|
| Fichiers `.env` réels | **Aucun suivi** (`.env` est ignoré ; `.env.example` et `frontend/.env.example` sont les seuls présents) |
| Clés privées / certificats / KEK | **Aucun suivi** (`*.key`, `*.pem`, `secrets/`, `certs/` ignorés) |
| Bases de données | **Aucune suivie** (`*.db`, `*.sqlite` ignorés) |
| Modèles biométriques (`*.onnx`) | **Aucun suivi** |
| Données biométriques (images, gabarits) | **Aucune suivie** (`datasets/`, `eval/cache/`, `eval/subjects.csv` ignorés) |
| Jetons / identifiants réels | **Aucun trouvé** : les valeurs de type mot de passe/jeton dans `frontend/src/api/mock.js`, `client.test.js` et `Admin.test.jsx` sont des valeurs fictives de test (dont un secret TOTP d'exemple public), pas des secrets réels |
| Historique Git | Aucun `.env`, clé ou certificat n'a jamais été ajouté (`git log --diff-filter=A` sur les motifs correspondants : aucun résultat) |

## 5.2 Ce qui existe localement et doit être exclu de l'archive

Vérifié comme ignoré par Git (`git check-ignore`) :

- `.env` (valeurs locales) ;
- `secrets/` et `certs/` (vides dans l'état audité ; destinés aux clés et au certificat TLS, à exclure une fois générés) ;
- `datasets/` (376 Mo de données biométriques réelles LFW/FVC) ;
- `eval/cache/` (2 Mo de gabarits dérivés) et `eval/subjects.csv` ;
- `backend/data/biometric.db` (+ fichiers WAL/SHM) ;
- `frontend/node_modules/` (142 Mo), `backend/.venv/` (813 Mo) ;
- caches pytest/ruff/coverage, `frontend/dist/`, `M3_Files/`.

## 5.3 Risque principal : l'archive finale

Une archive fabriquée en zippant le dossier de travail contiendrait **environ 1,3 Go** de fichiers ignorés et, surtout, `.env`, les clés de développement, les certificats, la base locale, les gabarits en cache et 376 Mo de données biométriques réelles. C'est à la fois un risque de fuite et un livrable non conforme (taille, données tierces, licences).

**Recommandation** : produire l'archive depuis un clone propre ou avec `git archive` (4,9 Mo avant compression), jamais depuis le dossier de développement.

## 5.4 Autres constats de sécurité du livrable

- **Chemin local de développeur** : `docs/evidence/pytest_security.txt` contient un chemin `/Users/Apple/...` (environnement d'un membre). Ce n'est pas un secret, mais l'archive révèle une arborescence locale.
- **Captures d'écran** : `docs/evidence/integration/*.png` illustrent des scénarios où un secret TOTP est affiché une seule fois (scénario 3 de `docs/integration_checklist.md`). Contenu exact à vérifier visuellement avant remise ; si des secrets de test y figurent, les régénérer ou masquer les captures.
- **`.env.example`** : incomplet (pas de `CHALLENGE_STUB`) et invalide pour `ALLOWED_ORIGINS` (voir §6).
- **Dépendances** : `pip-audit` est déclaré et une preuve existe (`docs/evidence/static_analysis.txt`), mais la preuve est datée du 2026-12-08, antérieure au code final, et la CI ne rend pas Bandit bloquant.
- **Pas de `LICENSE`** : le code est livré sans licence explicite.
- **Données tierces** : les PDF du professeur et les captures sont versionnés ; les datasets ne le sont pas (licences LFW/FVC documentées dans `docs/data.md`).

---

# 6. Problèmes détectés

## Critique

| ID | Problème | Preuve |
|---|---|---|
| C-01 | **Archive naïve du dossier de travail** : inclurait `.env`, `datasets/` (données biométriques réelles), `eval/cache/`, la base locale, `.venv/` et `node_modules/` (~1,3 Go), ainsi que `secrets/` et `certs/` une fois générés. | `git check-ignore` + tailles mesurées (`du`) |

## Élevée

| ID | Problème | Preuve |
|---|---|---|
| E-01 | **Le README ne documente ni installation, ni configuration, ni démarrage, ni tests** (13 critères R03/R05–R16 non conformes). Le livrable demandé est un README d'installation/exécution. | `README.md` ; grille §3 |
| E-02 | **`.env.example` invalide** : `ALLOWED_ORIGINS` n'est pas au format JSON attendu par Pydantic. Le backend ne démarre pas après la copie standard. | Reproduit : `SettingsError: error parsing value for field "allowed_origins"` |
| E-03 | **Chemin Docker incomplet** : `backend/Dockerfile` n'installe pas `insightface`/`onnxruntime` (visage indisponible en conteneur) ; `docker-compose.yml` exige `certs/` et `secrets/` absents d'un clone propre, sans procédure dans le README. | `backend/Dockerfile`, `docker-compose.yml` l.12-19 et 40 ; `grep` sans résultat |
| E-04 | **Suite de tests backend incomplète sans les dépendances d'évaluation** : 4 modules en erreur de collecte (`matplotlib`). La CI installe `eval/requirements-eval.txt`, le README ne le mentionne pas. | Run propre : `ModuleNotFoundError: No module named 'matplotlib'` |
| E-05 | **README trompeur sur les chemins** : renvoie vers `Docs/` alors que le dossier est `docs/`, et ne référence pas `docs/verification.md` qui contient pourtant l'essentiel de l'installation. | `README.md` l.88 et 154 ; `ls docs` |

## Moyenne

| ID | Problème | Preuve |
|---|---|---|
| M-01 | **Scripts non portables sous Windows** : `scripts/gen_dev_keys.py` et `scripts/create_admin.py` plantent sur un affichage emoji en console cp1252 (`UnicodeEncodeError`). | Reproduit dans la copie propre |
| M-02 | **Gel sensible aux fins de ligne** : les SHA-256 épinglés de `backend/config/*.json` correspondent au contenu LF ; un checkout/archive Windows en CRLF fait échouer 5 tests. `.gitattributes` ne couvre que `eval/results/**`. | CRLF : 5 failed ; LF : 506 passed |
| M-03 | **Chemin local de développeur versionné** dans `docs/evidence/pytest_security.txt`. | Ligne 7 |
| M-04 | **Versions Python contradictoires** : 3.11 (README/CI/Docker) vs 3.14 (PROJECT_CONTEXT, environnement local, artefacts d'évaluation). Aucune contrainte `requires-python`. | `README.md`, `ci.yml`, `Dockerfile`, `docs/PROJECT_CONTEXT.md`, `env.txt` |
| M-05 | **Captures d'écran à vérifier** (secrets TOTP de test éventuels). | `docs/evidence/integration/*.png` |
| M-06 | **Absence de `LICENSE`**. | Racine du dépôt |
| M-07 | **`docs/T21_execution_report.md` supprimé mais non commité** dans l'arbre de travail. | `git status` : ` D` |
| M-08 | **Procédure d'obtention des modèles et datasets absente du README** (R15), alors que les scripts existent. | `scripts/download_models.py`, `docs/data.md` |
| M-09 | **`docs/api.md` contredit le code** sur l'enrôlement (visage seul vs visage et/ou empreinte). | `docs/api.md` l.33 vs `backend/app/api/routes/subjects.py` |

## Faible

| ID | Problème | Preuve |
|---|---|---|
| F-01 | Montage `./frontend/dist` inutilisé dans le proxy Caddy. | `docker-compose.yml` l.41 |
| F-02 | Capture nommée `11_degraded_mode.png.png` (double extension). | `docs/evidence/integration/` |
| F-03 | `.env.example` ne déclare pas `CHALLENGE_STUB`. | `.env.example` |
| F-04 | Branche `main` locale en retard de 6 commits sur `origin/main`. | `git rev-list --count main..origin/main` |
| F-05 | `backend/pyproject.toml` ne contient pas de section `[project]` : le backend n'est pas installable comme paquet (seul `requirements.txt` est prévu). | `backend/pyproject.toml` |
| F-06 | Le README ne mentionne pas `proxy/`, `scripts/`, `secrets/`, `certs/` dans son arborescence. | `README.md` §3 |

---

# 7. Corrections recommandées

| ID | Fichier concerné | Problème | Correction proposée | Validation |
|---|---|---|---|---|
| C-01 | Procédure d'archivage | Archive naïve | Créer l'archive depuis un clone propre ou `git archive` ; ne jamais zipper le dossier de travail. | `git archive HEAD -o livrable.zip` puis vérifier `unzip -l livrable.zip | grep -E '\.env$|secrets/|datasets/|node_modules|\.venv'` → aucun résultat |
| E-01 | `README.md` | Aucune documentation d'installation/exécution | Ajouter les sections : prérequis, dépendances, configuration, base, démarrage backend/frontend/Docker, URLs, tests, arrêt, remise à zéro, données, dépannage (reprendre `docs/verification.md`). | Suivre le README depuis un clone propre jusqu'à `GET /health` = 200 |
| E-02 | `.env.example` | `ALLOWED_ORIGINS` non JSON | Écrire `ALLOWED_ORIGINS=["http://localhost:5173"]` (et documenter le format). | `cp .env.example .env && cd backend && python -c "from app.main import app"` |
| E-03 | `backend/Dockerfile`, `docker-compose.yml`, `README.md` | Dépendances visage absentes ; certs/secrets requis | Installer `requirements-face.txt` dans l'image ; documenter `gen_dev_keys.py` et `gen_certs.sh` avant `docker compose up`. | `docker compose up --build` puis enrôlement visage = 201 |
| E-04 | `README.md` (tests) | Dépendances d'évaluation non documentées | Documenter `pip install -r eval/requirements-eval.txt` pour la suite backend complète. | `cd backend && python -m pytest -q` → 506 passed |
| E-05 | `README.md` | `Docs/` au lieu de `docs/` ; `verification.md` non référencé | Corriger la casse et lister `docs/verification.md` dans §8. | Lien valide sur Linux |
| M-01 | `scripts/gen_dev_keys.py`, `scripts/create_admin.py` | `UnicodeEncodeError` cp1252 | Retirer les emojis ou forcer `sys.stdout.reconfigure(encoding='utf-8')`. | `python scripts/gen_dev_keys.py` sans variable d'environnement |
| M-02 | `.gitattributes` | Empreintes sensibles aux fins de ligne | Ajouter `backend/config/*.json text eol=lf` (et vérifier les SHA-256). | `git ls-files --eol backend/config/*.json` → `w/lf` ; `pytest tests/biometrics/test_eval_frozen.py` |
| M-03 | `docs/evidence/pytest_security.txt` | Chemin `/Users/Apple/...` | Régénérer la preuve sur un environnement neutre ou anonymiser le chemin. | `grep -rn "/Users/\|C:\\\\Users" docs/evidence` → aucun résultat |
| M-04 | `README.md`, `requirements*.txt`, `PROJECT_CONTEXT` | Versions Python contradictoires | Choisir 3.11 (CI/Docker) comme version de référence et la déclarer partout ; mettre à jour le contexte. | `grep -rn "3\.1[14]" README.md docs/PROJECT_CONTEXT.md` |
| M-05 | `docs/evidence/integration/*.png` | Secrets TOTP éventuels | Inspecter ; masquer ou régénérer si nécessaire. | Revue visuelle |
| M-06 | Racine | Pas de licence | Ajouter un `LICENSE` adapté à la diffusion académique. | Fichier présent |
| M-07 | `docs/T21_execution_report.md` | Suppression non commitée | Committer la suppression ou restaurer le fichier. | `git status` propre |
| M-08 | `README.md` | Modèles/datasets non documentés | Ajouter `download_models.py`, `DATA_DIR` et les licences (renvoi `docs/data.md`). | Section présente |
| M-09 | `docs/api.md` | Contredit le code | Corriger la description de `POST /subjects/` (visage et/ou empreinte). | `curl -F face=... -F fingerprint=...` → 201 |
| F-01 | `docker-compose.yml` | Montage inutile | Supprimer `./frontend/dist:/srv/frontend:ro`. | `docker compose config` |
| F-02 | `docs/evidence/...` | Double extension | Renommer le fichier et la référence dans la checklist. | Lien valide |
| F-03 | `.env.example` | `CHALLENGE_STUB` absent | Ajouter `CHALLENGE_STUB=false` avec commentaire. | Présent |
| F-04 | Git local | `main` en retard | `git pull` sur `main` (hors de cet audit). | À jour |

**Aucune de ces corrections n'a été appliquée** : l'audit est en lecture seule et attend l'autorisation de l'équipe.

---

# 8. Verdict final

## **NON CONFORME**

**Justification** : le volet « code source complet (backend + frontend) » est satisfait (tous les modules, tests, configurations, scripts et dépendances sont versionnés, et l'application s'installe, démarre et passe ses tests dans une copie propre après corrections). En revanche, le volet « Documentation d'installation et d'exécution (README) » n'est pas satisfait : 13 des 16 critères de la grille README sont non conformes, et le README ne permet pas à une personne extérieure d'installer ou de lancer le projet sans instructions supplémentaires. S'y ajoutent deux blocages reproductibles (`.env.example` invalide, dépendances d'évaluation non documentées) et un risque d'archive naïve contenant des secrets et des données biométriques.

Le dépôt peut raisonnablement passer à **CONFORME** après : réécriture du README à partir de `docs/verification.md`, correction de `.env.example`, ajout des dépendances d'évaluation et du modèle visage dans la documentation Docker, correction des scripts Windows, et fabrication de l'archive via `git archive`.

---

## Annexe A. Preuves rassemblées pendant l'audit

| Preuve | Emplacement / commande |
|---|---|
| Inventaire Git | `git ls-files` : 357 fichiers suivis |
| Archive propre | `git archive HEAD | wc -c` : 4 915 200 octets |
| Aucun secret suivi | `git ls-files | grep -Ei '\.env$|\.key$|\.pem$|\.db$'` : aucun résultat |
| Aucun secret dans l'historique | `git log --all --diff-filter=A --name-only | grep -Ei '\.env$|\.key$|\.pem$'` : aucun résultat |
| Fichiers ignorés vérifiés | `git check-ignore -v .env secrets certs datasets eval/cache ...` |
| `.env.example` invalide | `SettingsError: error parsing value for field "allowed_origins"` |
| Scripts Windows | `UnicodeEncodeError: 'charmap' codec` (gen_dev_keys.py, create_admin.py) |
| Backend opérationnel | `GET /health` → `{"status":"ok"}` ; 8 tables créées |
| Frontend opérationnel | `GET http://127.0.0.1:5180/` → HTTP 200 |
| Tests backend (copie propre, LF) | `506 passed, 1 skipped` en 144,53 s |
| Tests frontend | `41 passed` (16 fichiers) |
| Lint/build frontend | `eslint src` OK ; `vite build` OK |
| Docker Compose | `docker compose config` OK (build non exécuté) |
| Chemin local versionné | `docs/evidence/pytest_security.txt` l.7 |

## Annexe B. Réserves méthodologiques de l'audit

- Python 3.11 n'était pas disponible sur la machine d'audit : l'essai a été fait en 3.14.4, comme l'environnement local de l'équipe. La CI/Docker utilisent 3.11 ; le comportement peut différer.
- Les dépendances lourdes du visage (`requirements-face.txt`) n'ont pas été réinstallées dans la copie propre ; les tests du modèle visage sont de toute façon ignorés sans `FACE_MODEL_TESTS=1`.
- Le build Docker complet n'a pas été exécuté (temps, absence de certificats/clés dans une copie propre).
- `mkcert` n'étant pas installé, la génération des certificats n'a pas été testée.
- Les captures d'écran n'ont pas été inspectées visuellement ; leur contenu exact reste à vérifier.
- **Évolution de l'arbre de travail pendant l'audit** : à la fin de l'audit, `git status` signale la suppression non commitée de `docs/Document 1/2/3*.pdf`, `docs/gantt_V1.png`, `docs/ligne_de_temps_V1.png`, `docs/T21_oral_preparation.md` et `docs/T21_execution_report.md`. Ces suppressions n'ont pas été faites par l'audit (aucune commande d'écriture sur le dépôt d'origine) ; elles sont probablement le fait d'un processus ou d'une action extérieure. L'audit du contenu versionné porte sur `HEAD`, où ces fichiers existent toujours.


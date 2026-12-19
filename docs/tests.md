# Stratégie de tests, commandes et preuves (`T22.4`)

Ce document centralise la stratégie de vérification, les commandes exécutables, l'état réel de la couverture, l'index des preuves enregistrées dans `docs/evidence/` et la correspondance **exigence / menace → test automatisé**.

> **Honnêteté des chiffres :** seuls les résultats effectivement observés lors d'une exécution sont cités. Tout résultat non relancé dans l'environnement courant est explicitement signalé avec la commande de vérification correspondante.

---

## 1. Stratégie de tests

Le projet applique le principe de **test croisé** (un module est testé par un membre différent de son auteur) sur 7 niveaux :

| Niveau | Cible principale | Outil | Emplacement |
|---|---|---|---|
| Unitaires backend | Crypto AEAD, clés, pseudonymisation, Argon2id, TOTP, JWT, RBAC, signatures, fusion, décision, audit | `pytest` | `backend/tests/unit/`, `backend/tests/decision/`, `backend/tests/biometrics/fusion/` |
| Biométrie (sans modèle lourd en CI) | Contrats visage/empreintes, qualité, I/O TIFF/PNG/JPEG, prétraitement, matcher, sérialisation | `pytest` | `backend/tests/biometrics/` (tests modèle réel derrière `FACE_MODEL_TESTS=1`) |
| Intégration backend | Flux auth, opérateurs, défi/nonces, cycle de vie sujets, matching 1:1 / 1:N, décisions HMAC, chaîne et routes d'audit | `pytest` + `TestClient` | `backend/tests/integration/` |
| Sécurité & contrôle d'accès | JWT falsifié/`alg:none`/expiré/révoqué, brute force, RBAC exhaustif, rejeu, injections SQL, uploads malveillants, logs masqués, vecteur WebCrypto | `pytest`, `bandit`, `pip-audit` | `backend/tests/security/` |
| Frontend | Client API, contrats multipart/JSON, clés/signatures WebCrypto, session mémoire, pages et routes protégées par rôle | `vitest` + Testing Library | `frontend/src/**/*.test.{js,jsx}` |
| Bout en bout (E2E) | Parcours complet HTTPS (auth, défi ECDSA r‖s, enrôlement, 1:1, 1:N, validation, révocation, audit) | `scripts/smoke_e2e.py` (`httpx`) | `scripts/smoke_e2e.py` |
| Évaluation biométrique | Manifeste chimérique, scores, calibration `dev`, gel T21.1, évaluation `test --frozen`, comparaison, robustesse, biais, attaque mono-modalité, cohérence API | `pytest` + `python -m eval.*` | `eval/test_*.py`, `backend/tests/biometrics/test_eval_*.py` |

La CI GitHub Actions (`.github/workflows/ci.yml`) exécute à chaque push/PR sur `main` ou `feat/**` : `bandit`, `ruff check backend/app` et `pytest -q` (Python 3.11).

---

## 2. Commandes d'exécution

### 2.1 Backend — tests, couverture, lint et analyse statique

```bash
cd backend
python -m pip install -r requirements.txt -r requirements-dev.txt -r ../eval/requirements-eval.txt

# Suite complète légère (sans poids InsightFace)
pytest -q

# Suite avec rapport de couverture (objectif >= 70 % sur security et decision)
pytest -q --cov=app --cov-report=term-missing

# Suites ciblées
pytest -q tests/security/
pytest -q tests/integration/
pytest -q tests/biometrics/fusion tests/decision

# Tests du vrai modèle visage InsightFace (hors CI)
pip install -r requirements-face.txt
FACE_MODEL_TESTS=1 pytest -q tests/biometrics/test_face_embedder.py

# Qualité et sécurité statique
ruff check app
bandit -q -r app -ll
pip-audit -r requirements.txt
```

### 2.2 Frontend — tests, lint et garde anti-mock

```bash
cd frontend
npm ci
npm test        # Windows PowerShell : npm.cmd test
npm run lint    # Windows PowerShell : npm.cmd run lint
npm run build   # Vérification de compilation Vite
```

*(Le build Docker `frontend/Dockerfile` bloque en plus toute présence de `MOCK_ROUTE_NOT_FOUND` dans `dist/assets/*.js`.)*

### 2.3 Évaluation, TLS et smoke test

```bash
# Tests unitaires des scripts d'évaluation (depuis la racine)
python -m pip install -r eval/requirements-eval.txt
pytest -q eval/

# Vérification TLS, redirection 308, en-têtes de sécurité et refus TLS 1.1
bash scripts/check_tls.sh

# Smoke test E2E (base de test dédiée uniquement — voir docs/api.md)
python scripts/smoke_e2e.py --ca-bundle certs/localhost.pem --confirm-test-data-changes
```

---

## 3. Résultats vérifiés et état de la couverture

| Vérification | Résultat observé | Source / date |
|---|---|---|
| Frontend (`vitest run`) | **16 fichiers passés, 41 tests passés** | Exécution locale T22 (2026-12-19) |
| Backend + sécurité + éval (`pytest -q`) | **524 passed, 1 skipped**, 2 warnings (`62.98 s`) — tous les tests backend, sécurité, audit et évaluation passent (le test ignoré requiert `FACE_MODEL_TESTS=1`) | Exécution locale `backend\.venv` (2026-12-19) |
| Backend + sécurité (preuve figée antérieure) | **205 passed, 1 skipped**, 2 warnings (`slowapi`) | [`docs/evidence/pytest_security.txt`](evidence/pytest_security.txt) (2026-12-08) |
| Analyse statique (`bandit` + `ruff`) | Ruff (`app`, tests d'audit restaurés, `scripts/smoke_e2e.py`) : `All checks passed!` (2026-12-19) ; Bandit archivé : `No issues identified` (2 157 LOC, 1 Low / 0 Medium / 0 High) | [`docs/evidence/static_analysis.txt`](evidence/static_analysis.txt) + exécution locale |
| TLS & en-têtes Caddy | Redirection 308 HTTPS, HSTS/CSP/nosniff/no-referrer/Permissions-Policy présents, TLS 1.1 refusé, en-tête `Server` absent | [`docs/evidence/tls_check.txt`](evidence/tls_check.txt) |
| Audit des dépendances (`pip-audit`) | Section présente mais **sortie vide** dans le rapport archivé | [`docs/evidence/static_analysis.txt`](evidence/static_analysis.txt) — ❓ à relancer avec `pip-audit -r backend/requirements.txt` |
| Couverture `pytest --cov=app` (objectif ≥ 70 % sur `security` et `decision`) | **TOTAL : 91 %** (2 371 instructions, 202 manquées) — `security` **96,1 %**, `decision` **91,0 %**, `audit` **98,0 %**, `storage` **97,4 %**, `services` **100,0 %**, `core` **91,3 %**, `api` **90,2 %**, `biometrics` **87,5 %** (`face/embedding.py` à 34 % hors `FACE_MODEL_TESTS=1`) | Exécution locale `backend\.venv` (2026-12-19) |
| Cohérence API / hors ligne & latence (T21.5) | 16/16 requêtes cohérentes (écart max `0.0`), 28 réponses scannées / 629 littéraux interdits / 0 fuite ; latence visage seul : `/verify` médiane `0.610 s`, `/identify` (502 réf.) médiane `0.693 s` ; profil bimodal informatif hors cible (`4.130 s` / `5.121 s`) | [`docs/evaluation.md`](evaluation.md) et `eval/results/test/api_consistency.json` |
| `scripts/smoke_e2e.py` | ✅ Contrat `IdentifyResponse` aligné sur M2 (`query_id`, `zone`, `candidates[i].decision_id`) ; syntaxe validée (`py_compile` + `ruff`) et helpers testés (`test_smoke_e2e_helpers.py`). Exécution complète contre la stack Docker non relancée dans cette session | Corrigé sur `docs/T22-documentation` (2026-12-19) |

> **Fins de ligne Windows (CRLF → LF) :** `.gitattributes` impose désormais `text eol=lf` sur `backend/config/*.json` (en plus de `eval/results/**`), afin que les empreintes SHA-256 vérifiées par `eval/freeze_guard.py` restent strictement identiques entre Windows et Linux (`5db7075a…` et `2635b249…`).

---

## 4. Index des preuves (`docs/evidence/`)

| Preuve | Contenu |
|---|---|
| [`docs/evidence/pytest_security.txt`](evidence/pytest_security.txt) | Sortie archivée `pytest` (205 passed, 1 skipped) |
| [`docs/evidence/static_analysis.txt`](evidence/static_analysis.txt) | Sortie archivée Bandit, pip-audit (vide) et Ruff |
| [`docs/evidence/tls_check.txt`](evidence/tls_check.txt) | Contrôles HTTP→HTTPS 308, en-têtes de sécurité, refus TLS 1.1, suppression `Server` |
| [`docs/evidence/integration/01_login_dashboard.png`](evidence/integration/01_login_dashboard.png) | Connexion 2 étapes (`ADMIN`) |
| [`docs/evidence/integration/02_key_activated.png`](evidence/integration/02_key_activated.png) | Activation de la clé ECDSA P-256 (`ADMIN`) |
| [`docs/evidence/integration/03_admin_create_operators.png`](evidence/integration/03_admin_create_operators.png) | Création des opérateurs (secret TOTP affiché 1 fois) |
| [`docs/evidence/integration/04_enroll_success.png`](evidence/integration/04_enroll_success.png) | Enrôlement signé (`ENROLLER`) |
| [`docs/evidence/integration/05_verify_1to1.png`](evidence/integration/05_verify_1to1.png) | Vérification 1:1 et validation humaine (`IDENTIFIER`) |
| [`docs/evidence/integration/06_identify_1toN.png`](evidence/integration/06_identify_1toN.png) | Identification 1:N et candidats classés (`IDENTIFIER`) |
| [`docs/evidence/integration/07_admin_revoke_delete.png`](evidence/integration/07_admin_revoke_delete.png) | Révocation et suppression (`ADMIN`) |
| [`docs/evidence/integration/08_audit_verify_ok.png`](evidence/integration/08_audit_verify_ok.png) | Consultation et vérification de la chaîne (`AUDITOR`) |
| [`docs/evidence/integration/09_error_422_face.png`](evidence/integration/09_error_422_face.png) | Erreur biométrique `422` (`FACE_BLURRY` / `FACE_NONE`) |
| [`docs/evidence/integration/10_error_429_ratelimit.png`](evidence/integration/10_error_429_ratelimit.png) | Limitation de débit `429` sur `/auth/login` |
| [`docs/evidence/integration/11_degraded_mode.png.png`](evidence/integration/11_degraded_mode.png.png) | Affichage du bandeau de mode dégradé (nom de fichier d'origine à double extension `.png.png`) |

*(Le détail des 11 scénarios manuels est dans [`docs/integration_checklist.md`](integration_checklist.md).)*

---

## 5. Correspondance Exigences / Menaces → Tests

| Domaine / Exigence ou menace | Fichiers / fonctions de test | Preuve / observation |
|---|---|---|
| **Authentification forte & anti-usurpation (STRIDE : Spoofing)** : mot de passe Argon2id, TOTP, JWT, refus `alg:none`/payload falsifié/expiré/révoqué, blocage compte après 5 échecs | `backend/tests/unit/test_passwords.py`, `test_totp.py`, `test_sessions.py`, `backend/tests/integration/test_auth_routes.py`, `backend/tests/security/test_auth_attacks.py` (`test_alg_none_attack`, `test_tampered_payload`, `test_expired_token`, `test_revoked_token_rejected`, `test_suspended_operator_immediate_rejection`, `test_brute_force_lockout`) | `docs/security-tests.md`, `app/security` : **96,1 %** |
| **Contrôle d'accès / RBAC (STRIDE : Elevation of Privilege)** : matrice rôle × route, refus par défaut, suspension immédiate | `backend/tests/unit/test_rbac.py`, `backend/tests/security/test_rbac_exhaustive.py` (`test_rbac_exhaustive`), `backend/tests/integration/test_subjects.py` (`test_list_subjects_requires_authentication_and_role`), `test_matching.py` (`test_verify_requires_identifier_role`, `test_identify_requires_identifier_role`) | `docs/security-tests.md` |
| **Preuve cryptographique ECDSA P-256 & compatibilité WebCrypto** | `backend/tests/unit/test_signature.py`, `backend/tests/integration/test_challenge_pubkey.py` (`test_register_valid_p256_key`, `test_register_rsa_key_fails`, `test_register_p384_key_fails`), `backend/tests/security/test_webcrypto_vector.py`, `backend/tests/integration/test_smoke_e2e_helpers.py`, `frontend/src/crypto/keys.test.js`, `sign.test.js` | Formats P1363 64 octets vérifiés côté back et front |
| **Anti-rejeu (nonces à usage unique, horodatage ±60 s, concurrence)** | `backend/tests/integration/test_challenge_nonce.py`, `test_challenge_enforcement.py`, `test_replay.py` (`test_consume_already_used_nonce`, `test_consume_expired_nonce`, `test_concurrent_nonce_consumption`), `backend/tests/security/test_replay_signatures.py` (`test_replay_attack_rejected`, `test_expired_nonce_rejected`, `test_wrong_signature_rejected`, `test_wrong_path_rejected`, `test_old_timestamp_rejected`) | Rejeu → `409`, signature/chemin/horodatage invalide → `401` |
| **Chiffrement au repos & pseudonymisation (STRIDE : Tampering, Info Disclosure)** : AES-256-GCM enveloppe (DEK/KEK), HMAC-SHA256, aucun gabarit en clair en base | `backend/tests/unit/test_aead.py`, `test_keys.py`, `test_storage_crypto.py`, `test_pseudonym.py`, `backend/tests/integration/test_fingerprint_storage.py`, `test_storage_plaintext.py` (`test_database_contains_no_plaintext_templates`), `test_subjects.py` (`test_enroll_success_stores_encrypted_template`) | Aucun gabarit en clair dans la base — `app/storage` : **97,4 %** |
| **Injection & validation d'entrées/uploads (STRIDE : Tampering)** | `backend/tests/security/test_sql_injection.py` (`test_sql_injection_login`, `test_sql_injection_create_operator`), `backend/tests/security/test_uploads.py` (`test_reject_fake_image`, `test_reject_oversized_file`), `backend/tests/integration/test_subjects.py` (`test_oversized_upload_is_rejected`, `test_empty_upload_is_rejected`, `test_label_too_long_is_rejected`, `test_oversized_fingerprint_uses_fp_code`) | Uploads bornés à 5 Mo, signatures binaires vérifiées |
| **Protection des logs & absence de fuite API (STRIDE : Info Disclosure)** | `backend/tests/security/test_logs_protection.py` (`test_logs_mask_sensitive_data`), `backend/tests/unit/test_errors_logging.py`, `backend/tests/integration/test_matching.py` (`test_verify_acquisition_failure_is_audited_without_leak`, `test_identify_audit_has_no_biometric_data`, `test_templates_are_never_in_decision_rows`), `backend/tests/biometrics/test_eval_api_consistency.py` | 0 violation sur 629 littéraux interdits (T21.5) |
| **Déni de service (STRIDE : DoS)** : limitation de débit | `backend/tests/integration/test_ratelimit.py` (`test_login_rate_limit`) | Limite `10/min/IP` sur `/auth/login` et `/auth/totp` ; test de charge hors périmètre V1 |
| **Intégrité des décisions & validation humaine (risque faux positif 1:N)** | `backend/tests/decision/test_integrity.py`, `test_decision_service.py`, `test_engine.py`, `test_ranking.py`, `backend/tests/integration/test_matching.py` (`test_validate_records_human_outcome`, `test_validate_twice_is_409`, `test_validate_detects_tampered_decision`, `test_identify_gives_each_candidate_its_own_validatable_decision`) | Signature HMAC vérifiée ; altération ou double validation → `409` — `app/decision` : **91,0 %** |
| **Traçabilité / audit append-only chaîné SHA-256 (STRIDE : Repudiation)** | `backend/tests/unit/audit/` (`test_chain.py`, `test_models.py`, `test_sanitize.py`, `test_service.py`, `test_verify.py`), `backend/tests/unit/test_audit_port.py`, `backend/tests/integration/test_audit_routes.py`, `test_audit_event_names.py`, `test_audit_wiring.py` (`test_enrol_verify_revoke_are_in_the_chain`, `test_audit_entries_cannot_be_modified`), `frontend/src/pages/Audit.test.jsx` | Tests restaurés depuis `feat/T11-audit-chain` (perdus lors du merge PR #28) — `app/audit` : **98,0 %** |
| **Cycle de vie des sujets (enrôlement, versioning, révocation, effacement)** | `backend/tests/integration/test_subjects.py` (`test_enroll_both_modalities`, `test_enroll_fingerprint_only`, `test_enroll_second_modality_failure_leaves_nothing`, `test_reenroll_creates_new_version_and_archives_old`, `test_update_on_revoked_subject_is_409`, `test_revoke_then_delete_flow`, `test_list_subjects_excludes_deleted_and_validates_params`) | Révocation obligatoire avant `DELETE` (`409` sinon) |
| **Pipelines biométriques & fusion** | `backend/tests/biometrics/test_face_*.py`, `backend/tests/biometrics/fingerprint/test_*.py`, `backend/tests/biometrics/fusion/test_*.py`, `backend/tests/unit/test_m3_fusion_decision_contract.py` | `test_face_embedder.py` requiert `FACE_MODEL_TESTS=1` |
| **Reproductibilité, gel T21.1, non-fuite `dev`/`test` & évaluation** | `eval/test_dataset.py`, `test_prepare_dataset.py`, `test_config.py`, `test_compute_scores.py`, `test_evaluation.py`, `backend/tests/biometrics/test_eval_*.py`, `test_tune_fusion.py`, `test_calibrate_thresholds.py`, `test_identification.py` | Voir `docs/eval_freeze.md` et `docs/evaluation.md` |
| **Contrats API frontend & UX sécurité** | `frontend/src/api/client.test.js`, `contracts.test.js`, `frontend/src/state/session.test.js`, `frontend/src/components/*.test.jsx`, `frontend/src/pages/*.test.jsx` | 16 fichiers / 41 tests passés (`vitest run`) |
| **TLS & en-têtes HTTP** | `scripts/check_tls.sh` | `docs/evidence/tls_check.txt` |

> **Cohérence documentaire :** `docs/security-tests.md` a été mis à jour pour refléter la couverture effective de *Repudiation* par la chaîne d'audit (`backend/app/audit/`) et ses tests unitaires/d'intégration.


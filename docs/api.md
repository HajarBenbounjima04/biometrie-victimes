# Contrat d'API REST (harmonisé M2 / T22.3)

La source de vérité exécutable est la spécification OpenAPI générée par FastAPI :
- Via proxy HTTPS (Docker Compose) : `https://localhost:8443/api/openapi.json` (et `/api/docs` hors `production`).
- En local sans proxy : `http://127.0.0.1:8000/openapi.json` (et `/docs`).

> **Note de mise à jour T22.3 :** cette version remplace le contrat T20 antérieur pour refléter fidèlement les routes réellement implémentées dans `backend/app/api/routes/*.py` et les schémas `backend/app/api/schemas/*.py` (enrôlement bimodal, `PUT /subjects/{pseudonym}`, `query_id` + un `decision_id` par candidat en 1:N, alias `decision`/`outcome` et `comment` sur la validation).

---

## 1. Authentification et preuve cryptographique (défi ECDSA P-256)

- Toutes les routes protégées requièrent `Authorization: Bearer <access_token>` (JWT d'accès, TTL 15 min).
- Le statut de l'opérateur (`active`) et la révocation du jeton (`jti`) sont vérifiés en base à chaque requête.
- Les opérations marquées **Défi requis** (`backend/app/security/policy.py`) exigent en plus 3 en-têtes :
  - `X-Challenge-Nonce` : nonce obtenu via `GET /auth/challenge` (128 bits, TTL 60 s, usage unique, max 5 nonces actifs par opérateur).
  - `X-Challenge-Timestamp` : horodatage Unix en secondes (fenêtre ±60 s).
  - `X-Challenge-Signature` : signature ECDSA P-256 SHA-256 au format WebCrypto brut `r||s` (**64 octets**, P1363), encodée en **base64url sans padding**.
- Message exact signé :
  ```text
  <nonce>|<timestamp>|<METHODE>|/<chemin>
  ```
  Exemple : `abc123|1734618000|POST|/subjects/` (utiliser le chemin vu par FastAPI, sans le préfixe `/api` retiré par Caddy).
- Exemption explicite : `POST /operators/{operator_id}/pubkey` ne requiert pas de défi.
- Limitation de débit (`slowapi`) : `10/minute` par IP sur `POST /auth/login` et `POST /auth/totp` ; verrouillage de compte après 5 échecs de mot de passe (15 min).

---

## 2. Catalogue des routes

### 2.1 Système et authentification

| Méthode et route | Entrée | Réponse | Accès |
|---|---|---|---|
| `GET /health` | — | `{"status": "ok"}` | Public |
| `POST /auth/login` | JSON `{username, password}` | `{"status": "totp_required", "pre_token": "..."}` (TTL 5 min) | Public (10 req/min/IP) |
| `POST /auth/totp` | JSON `{pre_token, code}` | `TokenResponse`: `{access_token, refresh_token, token_type: "bearer"}` | Public (10 req/min/IP) |
| `POST /auth/refresh` | JSON `{refresh_token}` | `TokenResponse` (rotation : l'ancien refresh est révoqué) | Public (refresh valide) |
| `POST /auth/logout` | JSON `{refresh_token}` | `{"status": "logged_out"}` | Public (révoque le `jti` si valide) |
| `GET /auth/challenge` | — | `ChallengeResponse`: `{nonce}` | Tout opérateur authentifié |

### 2.2 Opérateurs (`backend/app/api/routes/operators.py`)

| Méthode et route | Entrée | Réponse | Rôle / Défi |
|---|---|---|---|
| `GET /operators/` | — | `OperatorSummary[]`: `[{id, username, role, status}]` | `ADMIN` |
| `POST /operators/` | JSON `{username, password, role}` | `201` `OperatorCreateResponse`: `{id, username, role, totp_secret, totp_uri}` (`totp_secret` affiché **une seule fois**) | `ADMIN`, **défi requis** |
| `PATCH /operators/{operator_id}/status` | JSON `{status}` (`active`, `suspended`, `revoked`) | `{"status": "success", "new_status": "..."}` | `ADMIN`, **défi requis** |
| `POST /operators/{operator_id}/pubkey` | JSON `{pubkey_spki_b64}` (SPKI DER base64, courbe P-256 uniquement) | `{"status": "success", "message": "Clé publique enregistrée."}` | `ADMIN`, `ENROLLER` (sans défi) |

### 2.3 Sujets biométriques (`backend/app/api/routes/subjects.py`)

Les champs fichiers multipart canoniques sont `face` et `fingerprint`. Les alias `image` (pour `face`) et `finger` (pour `fingerprint`) sont acceptés par `probe_files`. Taille max : **5 Mo** par fichier ; la signature binaire est contrôlée (pas seulement le `Content-Type`).

| Méthode et route | Entrée | Réponse | Rôle / Défi |
|---|---|---|---|
| `POST /subjects/` | multipart `face` et/ou `fingerprint` (alias `image`/`finger`), `label` facultatif (max 200 car.) | `201` `EnrollResponse`: `{pseudonym, modality, version, quality, templates: [{modality, version, quality}]}` (`modality` = `"face"`, `"fingerprint"` ou `"multimodal"`) | `ENROLLER`, **défi requis** |
| `PUT /subjects/{pseudonym}` | multipart `face` et/ou `fingerprint` (alias `image`/`finger`) | `EnrollResponse` (nouvelle version par modalité fournie ; l'ancienne passe en `archived`) | `ENROLLER`, **défi requis** |
| `GET /subjects?limit=10&offset=0` | `limit` ∈ `[1, 100]`, `offset` ≥ 0 | `SubjectList`: `{items: [{pseudonym, status, created_at}], total, limit, offset}` (exclut `deleted`, sans libellé ni gabarit) | `ADMIN`, `ENROLLER`, `AUDITOR` |
| `GET /subjects/{pseudonym}` | — | `SubjectMeta`: `{pseudonym, status, created_at, templates: [{modality, version, status}]}` | `ADMIN`, `ENROLLER`, `AUDITOR` |
| `POST /subjects/{pseudonym}/revoke` | — | `{"status": "revoked"}` | `ADMIN`, **défi requis** |
| `DELETE /subjects/{pseudonym}` | — | `{"status": "deleted"}` (`409` si non révoqué au préalable) | `ADMIN`, **défi requis** |

Toutes les images soumises sont validées et extraites **avant** toute écriture en base : en cas d'échec biométrique sur une modalité, aucun sujet orphelin n'est créé. Aucun descripteur brut ni libellé d'identité n'est retourné.

### 2.4 Vérification 1:1, identification 1:N et validation humaine (`matching.py`, `decisions.py`)

| Méthode et route | Entrée | Réponse | Rôle / Défi |
|---|---|---|---|
| `POST /verify` | multipart `pseudonym` (1–64 car.), `face` et/ou `fingerprint` (alias `image`/`finger`) | `VerifyResponse`: `{decision_id, pseudonym, zone, fused_score, mode, thresholds_version, face_score, finger_score}` | `IDENTIFIER`, **défi requis** |
| `POST /identify` | multipart `face` et/ou `fingerprint` (alias `image`/`finger`), `top_k` (1–20, défaut `5`) | `IdentifyResponse`: `{query_id, zone, candidates: [{decision_id, pseudonym, fused_score, zone, rank, ambiguous, face_score, finger_score}]}` | `IDENTIFIER`, **défi requis** |
| `POST /decisions/{decision_id}/validate` | JSON `{"decision": "CONFIRMED" \| "REJECTED", "comment": "..."}` (`outcome` accepté comme alias de `decision` ; `comment` optionnel, max 500 car.) | `ValidateResponse`: `{decision_id, outcome, status: "validated"}` | `IDENTIFIER`, **défi requis** |

En identification 1:N, **une décision signée HMAC distincte est créée pour chaque candidat** (reliées par `query_id`). L'opérateur humain valide ou rejette chaque candidat individuellement. Si le meilleur candidat est marqué `ambiguous: true` (marge avec le 2e candidat `< delta`), la `zone` globale vaut `"REVIEW"`.

### 2.5 Audit (`backend/app/api/routes/audit.py`)

| Méthode et route | Paramètres de requête autorisés | Réponse | Rôle |
|---|---|---|---|
| `GET /audit` | `limit` (1–200, défaut 50), `offset` (≥ 0), `action`, `actor`, `from`, `to` (tout autre paramètre → `422`) | `AuditListResponse`: `{items: [{id, ts, actor, action, target, result, details, prev_hash, hash}], total, limit, offset}` | `AUDITOR` |
| `GET /audit/verify` | — | `AuditVerifyResponse`: `{ok, checked, first_bad_id, reason}` (journalise `AUDIT_VERIFIED`) | `AUDITOR` |

---

## 3. Codes de réponse et erreurs biométriques

| Code HTTP | Signification / format |
|---|---|
| `200` / `201` | Succès (`201` pour `POST /operators/` et `POST /subjects/`) |
| `400` | Erreur métier (ex. nom d'opérateur déjà pris, auto-désactivation ADMIN) |
| `401` | Non authentifié, jeton invalide/expiré/révoqué, défi manquant, horodatage expiré, clé publique absente ou signature ECDSA invalide |
| `403` | Rôle insuffisant (`Droits insuffisants.`), compte suspendu/révoqué ou temporairement verrouillé |
| `404` | Opérateur, sujet (ou sujet révoqué sur `/verify`) ou décision introuvable |
| `409` | Nonce déjà consommé (rejeu), sujet inactif (`PUT`), sujet non révoqué (`DELETE`), décision déjà validée ou intégrité HMAC invalide |
| `422` | Validation Pydantic, paramètres de requête `/audit` interdits, ou `AcquisitionError` : `{"error": "acquisition_failed", "code": "...", "message": "..."}` |
| `429` | Limitation de débit dépassée (`10/minute/IP` sur `/auth/login` et `/auth/totp`) |
| `500` | Erreur interne générique (`{"error": "internal_error", "message": "Une erreur interne est survenue."}`) |
| `503` | Modèle biométrique indisponible (`{"error": "service_unavailable", "message": "Service temporairement indisponible."}`) |

Codes `AcquisitionError` mappés dans `backend/app/api/biometric_errors.py` (les détails techniques restent dans le journal serveur, jamais dans la réponse client) :

- **Visage :** `FACE_DECODE_ERROR`, `FACE_TOO_LARGE`, `FACE_TOO_SMALL`, `FACE_NONE`, `FACE_MULTIPLE`, `FACE_BLURRY`, `FACE_LOW_CONFIDENCE`.
- **Empreinte :** `FP_DECODE_ERROR`, `FP_TOO_LARGE`, `FP_TOO_SMALL`, `FP_LOW_CONTRAST`, `FP_TOO_FEW_MINUTIAE`.
- **Requête :** `PROBE_MISSING` (aucune image fournie), `NO_COMPARABLE_TEMPLATE` (aucun gabarit enregistré pour la modalité fournie).

---

## 4. Exemples `curl` (vérification de l'API)

### 4.1 Santé et authentification 2 étapes

```bash
# 1. Santé du service via Caddy TLS
curl -s --cacert certs/localhost.pem https://localhost:8443/api/health

# 2. Étape 1 : mot de passe -> pre_token
curl -s --cacert certs/localhost.pem -X POST https://localhost:8443/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"<MOT_DE_PASSE>"}'

# 3. Étape 2 : TOTP -> access_token + refresh_token
curl -s --cacert certs/localhost.pem -X POST https://localhost:8443/api/auth/totp \
  -H "Content-Type: application/json" \
  -d '{"pre_token":"<PRE_TOKEN>","code":"<CODE_TOTP>"}'
```

### 4.2 Récupération d'un nonce et requête signée (format WebCrypto `r||s`)

```bash
# Obtenir un nonce serveur (TTL 60 s, usage unique)
curl -s --cacert certs/localhost.pem https://localhost:8443/api/auth/challenge \
  -H "Authorization: Bearer <ACCESS_TOKEN>"

# Appeler une route protégée par défi (signature base64url sans padding de nonce|ts|POST|/subjects/)
curl -s --cacert certs/localhost.pem -X POST https://localhost:8443/api/subjects/ \
  -H "Authorization: Bearer <ENROLLER_ACCESS_TOKEN>" \
  -H "X-Challenge-Nonce: <NONCE>" \
  -H "X-Challenge-Timestamp: <UNIX_TS>" \
  -H "X-Challenge-Signature: <SIG_P1363_B64URL>" \
  -F "face=@face.jpg" \
  -F "fingerprint=@finger.png" \
  -F "label=Sujet-Test"
```

*(Sous Windows PowerShell, utiliser `curl.exe` plutôt que l'alias `curl`. La génération de signature ECDSA P-256 P1363 côté Python est implémentée dans `scripts/smoke_e2e.py` et vérifiée par `backend/tests/integration/test_smoke_e2e_helpers.py`.)*

### 4.3 Statut de vérification

- `scripts/smoke_e2e.py` est aligné sur le contrat M2 (`IdentifyResponse` vérifie `query_id`, `zone` et `candidates[i].decision_id`).
- L'exécution complète du script et des exemples `curl` contre une stack Docker active reste à effectuer lors de la vérification croisée T22.6.

---

## 5. Exécution du smoke test (`scripts/smoke_e2e.py`)

Installer les dépendances de `backend/requirements.txt` et `backend/requirements-dev.txt`, puis définir les identifiants et secrets TOTP de comptes dédiés au test (un par rôle) :

```powershell
$env:SMOKE_ADMIN_USERNAME = "..."
$env:SMOKE_ADMIN_PASSWORD = "..."
$env:SMOKE_ADMIN_TOTP_SECRET = "..."
$env:SMOKE_ENROLLER_USERNAME = "..."
$env:SMOKE_ENROLLER_PASSWORD = "..."
$env:SMOKE_ENROLLER_TOTP_SECRET = "..."
$env:SMOKE_IDENTIFIER_USERNAME = "..."
$env:SMOKE_IDENTIFIER_PASSWORD = "..."
$env:SMOKE_IDENTIFIER_TOTP_SECRET = "..."
$env:SMOKE_AUDITOR_USERNAME = "..."
$env:SMOKE_AUDITOR_PASSWORD = "..."
$env:SMOKE_AUDITOR_TOTP_SECRET = "..."
$env:SMOKE_FACE_IMAGE = "C:\chemin\vers\image-de-test.jpg"
python scripts\smoke_e2e.py --ca-bundle certs\localhost.pem --confirm-test-data-changes
```

Le script enregistre des clés éphémères en mémoire sur les comptes `ADMIN`, `ENROLLER` et `IDENTIFIER` (remplaçant leurs clés en base) et crée un sujet de test qui reste révoqué en base. **Ne jamais exécuter contre une base de démonstration finale.** `--insecure` est réservé aux tests locaux.

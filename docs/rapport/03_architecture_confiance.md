# 3. Architecture et chaîne de confiance numérique

> **Sources internes :** [`docs/architecture.md`](../architecture.md), [`docs/security.md`](../security.md), [`docker-compose.yml`](../../docker-compose.yml), [`proxy/Caddyfile`](../../proxy/Caddyfile) et [`backend/app/main.py`](../../backend/app/main.py).

---

## 3.1 Architecture globale : monolithe modulaire conteneurisé

Pour la V1 (délai de 10 jours, équipe de 4 étudiants), l'équipe a retenu un **monolithe modulaire** (sans microservices) déployé via Docker Compose avec trois services isolés :

- **`proxy` (`caddy:2.7`)** : seul point d'entrée exposé sur l'hôte (`8080` HTTP redirigé en `308` vers HTTPS, `8443` HTTPS TLS 1.2/1.3). Ajoute les en-têtes `HSTS`, `CSP`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, `Permissions-Policy: camera=(self)` et supprime l'en-tête `Server`.
- **`frontend` (`nginx:1.27-alpine`, port interne `5173`)** : SPA React compilée par Vite (`VITE_MOCK=false` verrouillé au build Docker ; le build échoue si `MOCK_ROUTE_NOT_FOUND` subsiste dans `dist/assets/*.js`).
- **`backend` (Python 3.11 + FastAPI, port interne `8000`)** : aucun port publié vers l'hôte. Utilisateur non-root (`appuser`), secrets et configuration montés en lecture seule (`:ro`), tampon éphémère `/app/tmp_raw` en `tmpfs`.

La séparation interne du backend repose sur des modules aux responsabilités strictes :
- `api/` : routage FastAPI, schémas Pydantic, validation bornée des uploads (`5 Mo` max), traduction sûre des erreurs biométriques.
- `security/` : Argon2id, TOTP, JWT, RBAC centralisé, vérification ECDSA P-256, anti-rejeu atomique.
- `biometrics/` : visage (`face/`), empreinte (`fingerprint/`), fusion (`fusion/`). Ne connaît ni la base ni l'API.
- `decision/` : seuils, zones (`ACCEPT` / `REVIEW` / `REJECT`), ambiguïté (`delta`), intégrité HMAC des décisions.
- `storage/` : ORM SQLAlchemy 2 (`SQLite`), chiffrement enveloppe AES-256-GCM (DEK/KEK), pseudonymisation HMAC-SHA256.
- `audit/` : journal append-only chaîné par SHA-256, assainissement par liste blanche, vérificateur d'intégrité.
- `services/` : orchestration de matching en mémoire (`matching.py`) et persistance/validation des décisions (`decisions.py`).

## 3.2 Frontières de confiance

1. **Navigateur / Client ↔ Reverse proxy Caddy (`TB1` ↔ `TB2`)** : zone réseau non fiable. Tout trafic passe en TLS 1.2/1.3 ; la clé privée ECDSA P-256 reste **non exportable** dans le navigateur (`IndexedDB` / WebCrypto).
2. **Proxy Caddy ↔ Backend FastAPI (`TB2` ↔ `TB3`)** : réseau Docker interne uniquement. Chaque requête authentifiée franchit le contrôle JWT, la vérification du statut `active` en base, la matrice RBAC et (pour les routes d'écriture sensibles) le défi-réponse anti-rejeu.
3. **Backend ↔ Stockage & secrets (`TB3` ↔ `TB4`)** : images brutes jamais persistées ; gabarits chiffrés par DEK unique enveloppée par la KEK ; libellés séparés dans `identity_map` (dérivation HKDF) ; secrets montés en lecture seule.
4. **Pipeline d'évaluation (`eval/` + `DATA_DIR`)** : strictement isolé de la pile applicative (non monté dans Docker, `eval/subjects.csv` et `eval/results/scores_*.csv` ignorés par Git).

## 3.3 Chaîne de confiance numérique

### Gestion des identités et authentification (en 2 étapes + limite V1)
- **Mots de passe :** hachés avec **Argon2id** (`argon2-cffi`, mémoire 64 Mo, 3 itérations, longueur 12–128 caractères), vérification factice anti-énumération (`verify_dummy_password`), verrouillage après 5 échecs (15 min).
- **Second facteur TOTP (`pyotp`) :** secret chiffré en base avec une clé dérivée de la KEK (HKDF-SHA256) ; anti-rejeu par suivi du `totp_last_step`.
- **Sessions JWT (`PyJWT`) :** `pre_token` (5 min), `access_token` (15 min), `refresh_token` (8 h avec rotation et révocation du `jti` en base). Les jetons sont conservés **en mémoire uniquement** côté frontend (jamais dans `localStorage`).
- **Limite documentée (mode dégradé V1) :** `degraded = False` est positionné par défaut dans les jetons JWT V1 ([`docs/security.md`](../security.md)). L'exigence `F-02b` (privilèges réduits en mode secours sans vérification biométrique de l'opérateur) est donc partiellement couverte et sera complétée en V2 via `POST /auth/biometric`.

### Autorisation (RBAC centralisé)
- Table unique `PERMISSIONS` dans `backend/app/security/rbac.py` avec refus par défaut sur 4 rôles : `ADMIN`, `ENROLLER`, `IDENTIFIER`, `AUDITOR`.
- Le statut de l'opérateur (`active` / `suspended` / `revoked`) est relu en base à chaque requête (une suspension est immédiate).

### Preuve cryptographique : choix « clé publique + défi-réponse » en V1 vs mini-PKI X.509 en V2
- **Mécanisme V1 implémenté :**
  1. Le navigateur génère une paire **ECDSA P-256** (clé privée non exportable) et transmet la clé publique SPKI DER en base64 via `POST /operators/{id}/pubkey` (rôles `ADMIN`, `ENROLLER`).
  2. Avant toute écriture sensible (`backend/app/security/policy.py`), le client demande un nonce serveur (`GET /auth/challenge`, 128 bits, TTL 60 s, max 5 nonces actifs par opérateur).
  3. Il signe `nonce|timestamp|METHODE|/chemin` en SHA-256 au format WebCrypto brut `r||s` (64 octets, base64url sans padding).
  4. Le serveur vérifie l'horodatage (±60 s), convertit `P1363 → DER`, vérifie la signature et **consomme le nonce de façon atomique** (rejeu → `409 Conflict`).
- **Justification du choix V1 :** cette approche démontre concrètement la non-répudiation technique, l'authentification forte de requête et la protection anti-rejeu sans introduire la complexité opérationnelle d'une autorité de certification (CA), de révocation CRL/OCSP et de renouvellement mTLS en 10 jours. Une **mini-PKI X.509 avec mTLS (`F-42`)** est planifiée en V2.

## 3.4 Hiérarchie des clés et intégrité des traces

Quatre clés aléatoires distinctes de 256 bits (`scripts/gen_dev_keys.py`, stockées hors dépôt dans `secrets/dev/`, permissions `600`) séparent strictement les usages :
- **`kek.key`** : chiffre les DEK (par gabarit) et dérive les clés HKDF (secret TOTP, libellés `identity_map`).
- **`jwt.key`** : signe et vérifie les jetons de session JWT.
- **`pseudo.key`** : génère les pseudonymes HMAC-SHA256 (`P-…`).
- **`decision.key`** : signe chaque décision stockée en base (`HMAC-SHA256`) ; toute altération est détectée lors de `POST /decisions/{id}/validate` (`409` + événement `SIGNATURE_INVALID`).

Le journal d'audit (`audit_log`) est protégé par des triggers SQLite **append-only** (interdisant `UPDATE`/`DELETE`) et une chaîne de hachage `hash = SHA256(entrée ‖ prev_hash)` vérifiable par `GET /audit/verify`.

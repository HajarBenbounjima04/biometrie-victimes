# Journal d'audit chaîné SHA-256 (`T11`)

> **Module :** `backend/app/audit/` · **Auteur :** M4 (Frontend & conformité) · **Relecteur :** M1 · **Testeur croisé :** M3

---

## 1. Modèle `audit_log` (ajout seul)

La table `audit_log` est définie dans [`backend/app/audit/models.py`](../backend/app/audit/models.py) sur le même `Base` SQLAlchemy que les autres modèles (`backend/app/core/db.py`).

| Colonne | Type | Rôle |
|---|---|---|
| `id` | `Integer` (PK, auto-incrément) | Ordre séquentiel strict des entrées |
| `ts` | `String` | Horodatage UTC au format ISO 8601 |
| `actor` | `String` (nullable, indexé) | Identifiant de l'opérateur (ou nom d'utilisateur sur échec de login) |
| `action` | `String` (indexé) | Événement normalisé issu de `AuditEvent` |
| `target` | `String` (nullable) | Cible de l'opération (ex. pseudonyme sujet, id opérateur) |
| `result` | `String` | `success`, `failure` ou `denied` |
| `details` | `Text` | JSON canonique nettoyé (jamais de secrets ni de biométrie) |
| `prev_hash` | `String(64)` | Empreinte SHA-256 de la ligne précédente (`"0"*64` pour la genèse) |
| `hash` | `String(64)` (unique) | Empreinte SHA-256 de l'entrée courante |

**Protection SQLite en ajout seul :** deux déclencheurs (`trg_audit_log_no_update` et `trg_audit_log_no_delete`) bloquent tout `UPDATE` et `DELETE` direct avec `RAISE(ABORT, 'audit_log is append-only')`.

---

## 2. Chaîne de hachage SHA-256

Implémentée dans [`backend/app/audit/chain.py`](../backend/app/audit/chain.py) et [`backend/app/audit/service.py`](../backend/app/audit/service.py) :

1. Les champs couverts par le hachage (`ts`, `actor`, `action`, `target`, `result`, `details`) sont sérialisés en **JSON canonique UTF-8** (`sort_keys=True`, `separators=(",", ":")`, `ensure_ascii=False`).
2. L'empreinte est calculée par :
   $$\text{hash}_i = \text{SHA-256}\big(\text{canonique}(\text{champs}_i) \,\|\, \text{prev\_hash}_i\big)$$
   avec $\text{prev\_hash}_1 = \text{"0"}^{64}$ (hash de genèse).
3. `append_event(...)` acquiert un verrou `threading.Lock`, lit la dernière ligne, calcule le hash, insère et effectue `flush()` (ou `commit()` si `commit=True`). Toute erreur d'écriture remonte explicitement (aucune perte silencieuse).
4. Le port partagé [`backend/app/core/audit_port.py`](../backend/app/core/audit_port.py) (`record(...)`) relie les modules M1, M2 et M3 à `append_event(..., commit=True)`.

---

## 3. Ce qui est journalisé et ce qui ne l'est jamais

- **Catalogue d'événements ([`events.py`](../backend/app/audit/events.py)) :** authentification (`LOGIN_SUCCESS`, `LOGIN_FAILURE`, `ACCOUNT_LOCKED`, `TOTP_FAILURE`, `TOKEN_REFRESH`, `TOKEN_REFRESH_FAILURE`, `LOGOUT`), contrôle d'accès/défi (`ACCESS_DENIED`, `REPLAY_REJECTED`, `SIGNATURE_INVALID`), opérateurs (`OPERATOR_CREATED`, `OPERATOR_STATUS_CHANGED`, `PUBKEY_REGISTERED`), sujets/gabarits (`ENROLL`, `ENROLL_SUBJECT`, `ENROLL_FAILED`, `SUBJECT_VIEWED`, `TEMPLATE_UPDATED`, `REENROLL_FACE`, `REENROLL_FAILED`, `TEMPLATE_REVOKED`, `REVOKE_SUBJECT`, `TEMPLATE_DELETED`, `DELETE_SUBJECT`), opérations biométriques/décisions (`VERIFY`, `IDENTIFY`, `DECISION_VALIDATED`, `THRESHOLDS_LOADED`) et audit (`AUDIT_VERIFIED`).
- **Nettoyage par liste blanche ([`sanitize.py`](../backend/app/audit/sanitize.py)) :**
  - **Autorisées :** uniquement les métadonnées techniques listées dans `ALLOWED_DETAIL_KEYS` (`mode`, `zone`, `count`, `thresholds_version`, `reason_code`, `reason`, `status`, `role`, `query_id`, `method`, `code`, `detail`, `version`, `jti`, `nonce`, `checked`, `first_bad_id`), avec troncature des chaînes à **200 caractères** et arrondi des flottants à 4 décimales.
  - **Jamais journalisés :** toute clé contenant `template`, `embedding`, `image`, `password`, `token`, `secret`, `signature` ou `minutiae` est systématiquement supprimée, ainsi que toute clé absente de la liste blanche.

---

## 4. Consultation, vérification API et commande CLI

- **Routes API ([`backend/app/api/routes/audit.py`](../backend/app/api/routes/audit.py)) — réservées au rôle `AUDITOR` :**
  - `GET /audit` : pagination bornée (`limit` ≤ 200, `offset` ≥ 0), filtres `action`, `actor`, `from`, `to` (lecture seule).
  - `GET /audit/verify` : exécute `verify_chain(db)`, journalise `AUDIT_VERIFIED` et retourne `{ok, checked, first_bad_id, reason}`.
- **Vérification en ligne de commande ([`scripts/verify_audit.py`](../scripts/verify_audit.py)) :**
  ```powershell
  .\.venv\Scripts\python.exe scripts\verify_audit.py
  ```
  - Retourne le code de sortie **`0`** si la chaîne est intacte, **`1`** dès la première rupture (`gap`, `prev_mismatch` ou `hash_mismatch`).

---

## 5. Limites connues (V1)

1. **Administrateur de base de données :** un utilisateur disposant d'un accès direct au fichier SQLite peut exécuter `DROP TRIGGER` puis modifier ou tronquer/réécrire toute la chaîne de hachage depuis le début. L'ancrage externe (WORM / signature HMAC externe) est prévu en V2/V3.
2. **Verrou mono-processus (`threading.Lock`) :** sérialise uniquement les threads d'un même processus Python (adapté à Uvicorn 1 worker en V1). Un déploiement multi-workers nécessitera un verrou transactionnel ou une séquence PostgreSQL (V2).
3. **Consultation complète en mémoire lors de `verify_chain` :** en V1, `verify_chain` parcourt toutes les lignes depuis la genèse (adapté au volume prototype).

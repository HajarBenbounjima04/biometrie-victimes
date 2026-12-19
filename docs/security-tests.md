# Matrice STRIDE – Vérification des menaces

| Menace | Description | Statut | Test / Preuve |
|---|---|---|---|
| **Spoofing** (Usurpation d'identité) | Un attaquant se fait passer pour un autre utilisateur. | ✅ Couvert | Tests `test_auth_attacks.py` (JWT forgé, payload falsifié, signature invalide). |
| **Tampering** (Modification de données) | Un attaquant modifie les données en transit ou au repos. | ✅ Couvert | Chiffrement AES-256-GCM (T10) + test `test_wrong_signature_rejected.py`. |
| **Repudiation** (Répudiation) | Un utilisateur nie avoir effectué une action. | ✅ Couvert | Chaîne d'audit append-only (`backend/app/audit/`) + tests `test_audit_wiring.py` (`test_enrol_verify_revoke_are_in_the_chain`, `test_audit_entries_cannot_be_modified`), `test_audit_event_names.py` et `GET /audit/verify`. |
| **Information Disclosure** (Fuite d'information) | Un attaquant accède à des données confidentielles. | ✅ Couvert | Test `test_logs_protection.py` (masquage des secrets) + test `test_database_contains_no_plaintext_templates.py` (pas de texte en clair dans la base). |
| **Denial of Service** (Déni de service) | Un attaquant sature le serveur. | ⚠️ Partiel | Rate limiting (T06) configuré, mais non testé sous forte charge (limite du prototype). |
| **Elevation of Privilege** (Escalade de privilèges) | Un utilisateur accède à des droits qu'il n'a pas. | ✅ Couvert | Test `test_rbac_exhaustive.py` (vérifie les rôles sur les routes) + `test_auth_attacks.py` (tentative de modification de rôle dans le JWT). |
| **Rejeu** (Replay Attack) | Un attaquant rejoue une requête valide. | ✅ Couvert | Test `test_replay_signatures.py::test_replay_attack_rejected` (nonce à usage unique). |
| **Injection SQL** | Un attaquant injecte du code SQL malveillant. | ✅ Couvert | Test `test_sql_injection.py` (tentative d'injection dans le login et la création d'opérateur). |

## Détail des tests

### Tests d'authentification (T19.3)
- `test_alg_none_attack` : JWT avec algorithme `none` refusé.
- `test_tampered_payload` : JWT avec rôle modifié refusé.
- `test_expired_token` : JWT expiré refusé.
- `test_revoked_token_rejected` : JWT révoqué refusé (a révélé un bug corrigé).
- `test_suspended_operator_immediate_rejection` : Opérateur suspendu bloqué.
- `test_brute_force_lockout` : Verrouillage après 5 échecs.

### Tests RBAC (T19.2)
- Vérifie que chaque route est protégée par le bon rôle (ADMIN, ENROLLER, IDENTIFIER, AUDITOR).

### Tests de rejeu et signature (T19.4)
- `test_replay_attack_rejected` : Un nonce ne peut être utilisé qu'une fois.
- `test_expired_nonce_rejected` : Nonce expiré refusé.
- `test_wrong_signature_rejected` : Signature invalide refusée.
- `test_wrong_path_rejected` : Signature pour une autre route refusée.
- `test_old_timestamp_rejected` : Timestamp trop ancien refusé.

### Tests d'injection SQL (T19.5)
- `test_sql_injection_login` : Tentative d'injection dans le login.
- `test_sql_injection_create_operator` : Tentative d'injection dans la création d'opérateur.

### Tests de protection des données (T19.6)
- `test_logs_mask_sensitive_data` : Les logs masquent les mots de passe et jetons.
- `test_database_contains_no_plaintext_templates` : Aucun gabarit en clair dans la base.

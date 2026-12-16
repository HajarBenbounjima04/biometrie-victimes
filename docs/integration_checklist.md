# Checklist d'intégration manuelle (`T20.2`)

> **Branche :** `fix/T20-integration` · **Environnement :** Docker Compose (`https://localhost:8443`)

| Scenario | Observed | Screenshot |
|---|---|---|
| 1. Login + TOTP (`ADMIN`) | Connexion en 2 étapes réussie, redirection vers `/`, rôle `ADMIN` affiché | `docs/evidence/integration/01_login_dashboard.png` |
| 2. Activation de clé (`ADMIN`) | Paire ECDSA P-256 générée, `POST /operators/{id}/pubkey` → `200 OK`, clé présente | `docs/evidence/integration/02_key_activated.png` |
| 3. Création d'opérateurs (`ADMIN`) | Création `ENROLLER`, `IDENTIFIER`, `AUDITOR` (secret TOTP affiché 1 fois) | `docs/evidence/integration/03_admin_create_operators.png` |
| 4. Enrôlement (`ENROLLER`) | `POST /subjects/` signé → `201 Created`, pseudonyme affiché, champs fichiers vidés | `docs/evidence/integration/04_enroll_success.png` |
| 5. Vérification 1:1 (`IDENTIFIER`) | `POST /verify` → scores + `ZoneBadge` + validation humaine `POST /decisions/{id}/validate` | `docs/evidence/integration/05_verify_1to1.png` |
| 6. Identification 1:N (`IDENTIFIER`) | `POST /identify` → candidats classés, mention permanente de tri, confirmation/rejet | `docs/evidence/integration/06_identify_1toN.png` |
| 7. Révocation & suppression (`ADMIN`) | `POST /subjects/{id}/revoke` puis `DELETE /subjects/{id}` avec confirmation en 2 étapes | `docs/evidence/integration/07_admin_revoke_delete.png` |
| 8. Audit & vérification de chaîne (`AUDITOR`) | `GET /audit` filtré/paginé + `GET /audit/verify` → `Chaîne valide (OK)` | `docs/evidence/integration/08_audit_verify_ok.png` |
| 9. Image floue / sans visage (`422`) | `ErrorBanner` affiche le message français + code (`FACE_BLURRY` / `FACE_NONE`) + conseil | `docs/evidence/integration/09_error_422_face.png` |
| 10. Limitation de débit (`429`) | > 5–10 tentatives `/auth/login` → message `Trop de tentatives. Réessayez dans un instant.` | `docs/evidence/integration/10_error_429_ratelimit.png` |
| 11. Mode dégradé (`degraded: true`) | Bandeau permanent visible, actions d'écriture masquées/désactivées |`docs/evidence/integration/11_degraded_mode.png` |

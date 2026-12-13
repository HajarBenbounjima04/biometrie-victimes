# Checklist d'intégration manuelle (`T20.2`)

> **Branche :** `fix/T20-integration` · **Environnement :** Docker Compose (`https://localhost:8443`)

| Scenario | Expected | Observed | Screenshot | Status |
|---|---|---|---|---|
| 1. Login + TOTP (`ADMIN`) | Connexion en 2 étapes réussie, redirection vers `/`, rôle `ADMIN` affiché | _À compléter après test_ | `docs/evidence/integration/01_login_dashboard.png` | ⏳ |
| 2. Activation de clé (`ADMIN`) | Paire ECDSA P-256 générée, `POST /operators/{id}/pubkey` → `200 OK`, clé présente | _À compléter après test_ | `docs/evidence/integration/02_key_activated.png` | ⏳ |
| 3. Création d'opérateurs (`ADMIN`) | Création `ENROLLER`, `IDENTIFIER`, `AUDITOR` (secret TOTP affiché 1 fois) | _À compléter après test_ | `docs/evidence/integration/03_admin_create_operators.png` | ⏳ |
| 4. Enrôlement (`ENROLLER`) | `POST /subjects/` signé → `201 Created`, pseudonyme affiché, champs fichiers vidés | _À compléter après test_ | `docs/evidence/integration/04_enroll_success.png` | ⏳ |
| 5. Vérification 1:1 (`IDENTIFIER`) | `POST /verify` → scores + `ZoneBadge` + validation humaine `POST /decisions/{id}/validate` | _À compléter après test_ | `docs/evidence/integration/05_verify_1to1.png` | ⏳ |
| 6. Identification 1:N (`IDENTIFIER`) | `POST /identify` → candidats classés, mention permanente de tri, confirmation/rejet | _À compléter après test_ | `docs/evidence/integration/06_identify_1toN.png` | ⏳ |
| 7. Révocation & suppression (`ADMIN`) | `POST /subjects/{id}/revoke` puis `DELETE /subjects/{id}` avec confirmation en 2 étapes | _À compléter après test_ | `docs/evidence/integration/07_admin_revoke_delete.png` | ⏳ |
| 8. Audit & vérification de chaîne (`AUDITOR`) | `GET /audit` filtré/paginé + `GET /audit/verify` → `Chaîne valide (OK)` | _À compléter après test_ | `docs/evidence/integration/08_audit_verify_ok.png` | ⏳ |
| 9. Image floue / sans visage (`422`) | `ErrorBanner` affiche le message français + code (`FACE_BLURRY` / `FACE_NONE`) + conseil | _À compléter après test_ | `docs/evidence/integration/09_error_422_face.png` | ⏳ |
| 10. Limitation de débit (`429`) | > 5–10 tentatives `/auth/login` → message `Trop de tentatives. Réessayez dans un instant.` | _À compléter après test_ | `docs/evidence/integration/10_error_429_ratelimit.png` | ⏳ |
| 11. Rejeu de requête signée (`409`) | Replay XHR dans DevTools d'une requête signée → `409 Conflict` | _À compléter après test_ | `docs/evidence/integration/11_error_409_replay.png` | ⏳ |
| 12. Mode dégradé (`degraded: true`) | Bandeau permanent visible, actions d'écriture masquées/désactivées | _À compléter après test_ | `docs/evidence/integration/12_degraded_mode.png` | ⏳ |

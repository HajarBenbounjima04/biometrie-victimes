# Contrat d'API (intégration T20)

La spécification FastAPI est publiée à `/openapi.json` (via le proxy local :
`https://localhost:8443/api/openapi.json`). Les routes protégées requièrent un jeton Bearer.
Les opérations d'écriture marquées ci-dessous requièrent aussi les en-têtes
`X-Challenge-Nonce`, `X-Challenge-Timestamp` et `X-Challenge-Signature`. La signature ECDSA
P-256 couvre `nonce|timestamp|METHODE|/chemin` en SHA-256 et est encodée en base64url sans
padding au format WebCrypto `r||s` (64 octets).

## Routes utilisées par le frontend et le smoke test

| Méthode et route | Corps / réponse utile | Rôle |
|---|---|---|
| `POST /auth/login` | JSON `username`, `password`; réponse `pre_token` | public |
| `POST /auth/totp` | JSON `pre_token`, `code`; réponse `access_token`, `refresh_token` | public |
| `POST /auth/refresh` | JSON `refresh_token`; nouvelle paire de jetons | public |
| `POST /auth/logout` | JSON `refresh_token` | public, jeton requis dans le corps |
| `GET /auth/challenge` | réponse `nonce` | tout opérateur authentifié |
| `GET /operators/` | liste `id`, `username`, `role`, `status` | ADMIN |
| `POST /operators/` | JSON `username`, `password`, `role` | ADMIN, défi requis |
| `POST /operators/{operator_id}/pubkey` | JSON `pubkey_spki_b64` (SPKI DER base64) | ADMIN, ENROLLER |
| `PATCH /operators/{operator_id}/status` | JSON `status`: `active`, `suspended` ou `revoked` | ADMIN, défi requis |
| `GET /subjects?limit=&offset=` | `{items:[{pseudonym,status}],total,limit,offset}` | ADMIN, ENROLLER, AUDITOR |
| `POST /subjects/` | multipart `image` obligatoire, `label` facultatif; réponse pseudonyme/modalité/version | ENROLLER, défi requis |
| `DELETE /subjects/{pseudonym}` | réponse `{status:"deleted"}` | ADMIN, défi requis |
| `POST /verify` | multipart `pseudonym`, `face` facultatif, `fingerprint` facultatif; réponse `VerifyResponse` | IDENTIFIER, défi requis |
| `POST /identify` | multipart `face`, `fingerprint`, `top_k`; réponse `IdentifyResponse` | IDENTIFIER, défi requis |
| `POST /decisions/{decision_id}/validate` | JSON `outcome`: `CONFIRMED` ou `REJECTED` | IDENTIFIER, défi requis |
| `POST /subjects/{pseudonym}/revoke` | réponse `{status:"revoked"}` | ADMIN, défi requis |
| `GET /audit?limit=&offset=&action=&actor=&from=&to=` | `AuditListResponse` | AUDITOR |
| `GET /audit/verify` | réponse `{ok,checked,first_bad_id,reason}` | AUDITOR |

L'enrôlement implémenté par le backend accepte uniquement une photo de visage (`image`).
La validation porte sur la décision globale et n'accepte pas de commentaire. `IdentifyResponse`
contient un `decision_id` commun à la liste de candidats; les champs de chaque candidat sont
`pseudonym`, `fused_score`, `zone`, `rank` et `ambiguous`.

## Exécution du smoke test

Installer les dépendances Python de `backend/requirements.txt` et `backend/requirements-dev.txt`,
puis définir les identifiants et secrets TOTP existants pour un compte de chaque rôle:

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
python scripts\smoke_e2e.py --confirm-test-data-changes
```

Le compte ADMIN enregistre les clés des comptes ADMIN, ENROLLER et IDENTIFIER. Le script remplace
leurs clés publiques en base par des clés générées en mémoire; ces comptes doivent donc être
dédiés au smoke test et ne pas être réutilisés pour l'interface après l'exécution. Il crée aussi
un sujet biométrique de test qui reste révoqué en base. Exécuter uniquement contre une base de
données de test. Pour un certificat local auto-signé, utiliser `--ca-bundle certs\localhost.pem`;
`--insecure` est réservé aux tests locaux. Identifiants, secrets TOTP, jetons et octets de l'image
ne sont jamais affichés ou enregistrés par le script.

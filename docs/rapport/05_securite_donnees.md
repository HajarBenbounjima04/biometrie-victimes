# 5. Sécurité, données, Privacy by Design et PIA simplifiée

> **Sources internes :** [`docs/security.md`](../security.md), [`docs/security-tests.md`](../security-tests.md), [`docs/tests.md`](../tests.md), [`docs/data.md`](../data.md) et le Cahier des charges (Partie V).

---

## 5.1 Analyse des menaces STRIDE (`T1`–`T13`)

| ID | Menace / scénario | Actif | Risque | Contre-mesure V1 | Statut V1 | Preuve / test |
|---|---|---|---|---|---|---|
| **T1** | Spoofing : photo présentée devant la caméra | Auth visage | Élevé | Contrôle qualité, fusion bimodale ; **liveness reporté en V2** | ⚠️ Partiel | Simulation au niveau des scores T21.7 (ne mesure pas le spoofing physique) |
| **T2** | Spoofing : image d'empreinte réutilisée | Auth empreinte | Moyen | Preuve cryptographique ECDSA + MFA TOTP | ✅ Implémenté | Rejet sans signature (`test_challenge_enforcement.py`) |
| **T3** | Rejeu d'une requête signée interceptée | API sensible | Élevé | Nonce serveur 128 bits à usage unique (TTL 60 s), horodatage ±60 s, consommation atomique | ✅ Couvert | `test_replay_signatures.py::test_replay_attack_rejected` (`409`), `test_replay.py` |
| **T4** | Manipulation des scores ou décisions en transit / en base | Décisions | Élevé | TLS 1.2/1.3 (Caddy), décisions signées HMAC-SHA256 (`decision.key`), journal chaîné | ✅ Couvert | `test_integrity.py`, `test_matching.py::test_validate_detects_tampered_decision` |
| **T5** | Vol / exfiltration de la base SQLite | Gabarits | Élevé | Chiffrement enveloppe AES-256-GCM (DEK aléatoire par gabarit, enveloppée par KEK hors dépôt) | ✅ Couvert | `test_storage_crypto.py`, `test_storage_plaintext.py` |
| **T6** | Fuite de données biométriques via l'API ou les logs | Gabarits, pseudonymes | Moyen | Aucun descripteur retourné, messages d'erreur génériques, filtre de masquage des logs | ✅ Couvert | `test_logs_protection.py`, T21.5 (`28` rép. / `629` littéraux / `0` violation) |
| **T7** | Escalade de privilèges (ex. `IDENTIFIER` → route `ADMIN`) | Fonctions sensibles | Élevé | RBAC centralisé (`PERMISSIONS`, refus par défaut), statut relu en base à chaque requête | ✅ Couvert | `test_rbac_exhaustive.py`, `test_auth_attacks.py` (`403`) |
| **T8** | Injection SQL, traversée de chemin, fichier piégé | API / stockage | Moyen | ORM SQLAlchemy paramétré, validation Pydantic, lecture bornée 5 Mo, signature binaire | ✅ Couvert | `test_sql_injection.py`, `test_uploads.py`, `bandit` |
| **T9** | Force brute mot de passe ou TOTP | Comptes | Moyen | Argon2id (64 Mo), verrouillage après 5 échecs (15 min), rate limiting `10/min/IP` (`slowapi`) | ✅ Couvert | `test_auth_attacks.py::test_brute_force_lockout`, `test_ratelimit.py` |
| **T10** | Répudiation d'une opération | Traçabilité | Moyen | Journal d'audit append-only (triggers SQLite) chaîné par SHA-256 + vérificateur | ✅ Couvert | `backend/tests/unit/audit/*`, `test_audit_routes.py`, `test_audit_wiring.py` |
| **T11** | Menace interne (`ADMIN` abusif, lecture massive) | Registre | Élevé | Séparation `ADMIN` / `AUDITOR` (`AUDITOR` seul lit l'audit) ; **alerte volume en V2** | ⚠️ Partiel | RBAC testé, revue manuelle des journaux |
| **T12** | Déni de service (inondation d'identifications) | Disponibilité | Moyen | Rate limiting `/auth/login` et `/auth/totp`, limite 5 Mo/image ; **pas de test de charge** | ⚠️ Partiel | `test_ratelimit.py` (test de charge hors périmètre V1) |
| **T13** | Faux positif en 1:N (erreur d'identification) | Personnes concernées | Élevé | **Validation humaine obligatoire (`RG-01`)**, zones `REVIEW`, marge d'ambiguïté `delta` | ✅ Couvert | `test_ranking.py`, `test_matching.py`, `RG-01` |

## 5.2 Politique de conservation et d'effacement (`RG-05`)

| Catégorie de données | Localisation V1 | Durée cible (démo) | Mécanisme de suppression |
|---|---|---|---|
| Images brutes (visage / empreinte) | Mémoire vive / `tmpfs` `/app/tmp_raw` | **0 s** après extraction | Jamais persistées ; libération mémoire |
| Nonces de défi | Table `nonces` | **60 s** (TTL technique) / 5 min max démo | Expiration + marquage `used` atomique |
| Gabarits biométriques chiffrés | Table `templates` | **30 jours** (démo) | Révocation obligatoire puis **effacement cryptographique** (suppression DEK + ligne, `DELETE /subjects/{pseudonym}`) |
| Table de correspondance (`identity_map`) | Table séparée (HKDF) | Liée au cycle de vie du sujet | Supprimée avec le sujet |
| Journaux d'audit (`audit_log`) | Base SQLite (append-only) | **12 mois** (démo) | Aucune donnée biométrique ni secret ; purge manuelle V1 / auto V2 |

*Limite connue :* l'effacement cryptographique ne détruit pas d'éventuelles sauvegardes antérieures de la base effectuées avant la suppression.

## 5.3 Privacy by Design & by Default

| Principe | Mise en œuvre concrète V1 | Preuve |
|---|---|---|
| **Finalité unique** | Registre académique d'aide à l'identification de victimes ; documentée dans `README.md` et l'interface | `README.md`, `01_cas_usage.md` |
| **Minimisation** | Aucune image brute conservée, aucun descripteur retourné par l'API, métadonnées paginées sur `GET /subjects` | `test_subjects.py`, `test_matching.py` |
| **Pseudonymisation** | `HMAC-SHA256` (`pseudo.key`) ; aucune identité civile dans `subjects` / `templates` | `test_pseudonym.py`, `storage/models.py` |
| **Confidentialité par défaut** | AES-256-GCM (DEK/KEK), TLS 1.2/1.3, en-têtes CSP/HSTS, jetons en mémoire côté client (pas de `localStorage`) | `test_aead.py`, `docs/evidence/tls_check.txt`, `frontend/src/state/session.test.js` |
| **Contrôle humain** | Aucune décision automatique ; validation individuelle par candidat en 1:N | `decisions.py`, `Identify.jsx` |
| **Transparence & absence de fuite** | Messages d'erreur génériques côté client, détails techniques confinés au journal assaini | `biometric_errors.py`, T21.5 (`0` violation) |
| **Intégrité & auditabilité** | Décisions signées HMAC + journal chaîné SHA-256 append-only vérifiable | `test_audit_wiring.py`, `test_audit_verify` |

## 5.4 Analyse d'impact simplifiée (PIA)

### 1. Description du traitement et finalité
- Accès sécurisé et interrogation expérimentale (1:1 / 1:N) d'un registre biométrique pseudonymisé (visage + empreinte) destiné à assister le pré-tri lors de l'identification de victimes de catastrophes naturelles.

### 2. Nécessité et proportionnalité
- Justifiée comme **complément de pré-tri rapide** lorsque les documents manquent (voir chapitre 1). Les alternatives non biométriques (ADN, dentition, registres) restent les méthodes de confirmation de référence. La proportionnalité est renforcée par la non-conservation du brut, la pseudonymisation et l'obligation de validation humaine.

### 3. Catégories de données
- **Opérateurs :** identifiant, hash Argon2id, secret TOTP chiffré, rôle, statut, clé publique ECDSA P-256 (aucune donnée biométrique opérateur stockée en V1).
- **Sujets (jeux publics uniquement) :** pseudonyme HMAC, gabarit chiffré AES-256-GCM, libellé facultatif chiffré dans `identity_map`.
- **Métadonnées techniques :** nonces, `jti` révoqués, scores/zones/décisions signées HMAC, journaux d'audit sans donnée biométrique.

### 4. Risques principaux pour les personnes concernées
| Risque | Gravité | Vraisemblance | Mesures réduisant le risque |
|---|---|---|---|
| **Fausse identification (faux positif 1:N)** | Très élevée | Moyenne (en large galerie) | Validation humaine obligatoire (`RG-01`), zone `REVIEW`, marge `delta`, confirmation médico-légale |
| **Fuite ou compromission du registre** | Très élevée | Faible (prototype local) | Chiffrement AES-256-GCM (DEK/KEK), pseudonymisation, TLS, RBAC, isolation Docker |
| **Détournement de finalité (surveillance)** | Élevée | Faible (prototype) | Finalité unique, RBAC strict, `AUDITOR` séparé, chaîne SHA-256 |
| **Discrimination / biais de performance** | Élevée | Inconnue (données insuffisantes) | Limite explicitement déclarée ; évaluation par sous-groupe requise avant tout déploiement |

### 5. Risques résiduels et avis
- **Risques résiduels majeurs :** absence de liveness (`T1`), clés locales hors HSM/Vault, mode dégradé V1 simplifié (`degraded = False`), déchiffrement en mémoire en 1:N, très faible effectif TEST et absence de métadonnées démographiques pour évaluer les biais.
- **Avis :** **acceptable uniquement comme prototype académique expérimental isolé.** Tout passage en production exigerait une PIA complète, des autorisations CNDP (art. 12), une évaluation sur données réelles représentatives et les mesures V2/V3 décrites au chapitre 8.

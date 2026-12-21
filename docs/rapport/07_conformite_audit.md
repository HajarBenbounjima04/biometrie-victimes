# 7. Matrice de conformité (`E1`–`E28`) et synthèse d'audit

> **Source des exigences :** `Document 1 – Cahier des charges` (§0.1, `E1` à `E28`). Chaque exigence est reliée à son contrôle réel dans le code et à sa preuve vérifiable. Les couvertures partielles sont indiquées explicitement.

---

## 7.1 Matrice exigences → contrôles → preuves

| ID | Exigence du cahier des charges | Statut V1 | Contrôle / module | Preuve |
|---|---|---|---|---|
| **E1** | ≥ 2 modalités (visage + empreinte) | ✅ Couvert | `app/biometrics/face/`, `app/biometrics/fingerprint/` | `docs/face_pipeline.md`, `docs/fingerprint.md` |
| **E2** | Enrôlement, extraction, 1:1 et/ou 1:N, décision | ✅ Couvert | `routes/subjects.py`, `routes/matching.py`, `routes/decisions.py` | `test_subjects.py`, `test_matching.py` |
| **E3** | Fusion multimodale et évaluation de son apport | ✅ Couvert | `app/biometrics/fusion/`, `eval/compare_modalities.py` | `eval/results/test/summary.json`, `06_evaluation_validation.md` |
| **E4** | Auth crypto, contrôle d'accès, confidentialité, intégrité, traçabilité | ✅ Couvert | `security/`, `storage/`, `decision/integrity.py`, `audit/` | `docs/security.md`, `docs/tests.md` |
| **E5** | Privacy by Design/Default, minimisation, pseudonymisation | ✅ Couvert | `storage/pseudonym.py`, `api/validation.py`, `tmpfs` | `test_pseudonym.py`, `05_securite_donnees.md` |
| **E6** | Menaces, contre-mesures, robustesse | ⚠️ Partiel | Matrice STRIDE `T1`–`T13`, `eval/robustness.py` (liveness V2, test charge V2) | `docs/security-tests.md`, `05_securite_donnees.md` |
| **E7** | Justification vs normes et textes | ✅ Couvert (prudent) | Analyse loi n° 09-08 & délibérations CNDP (sans revendiquer la conformité) | `02_juridique_ethique.md` |
| **E8** | Cas d'usage : acteurs, scénarios, risques, contraintes | ✅ Couvert | `Document 3`, `01_cas_usage.md` | `01_cas_usage.md` |
| **E9** | Justifier la biométrie vs alternatives non biométriques | ✅ Couvert | Tableau comparatif ADN / dentition / documents / proches / registres / MFA | `01_cas_usage.md` (§1.5–1.6) |
| **E10** | Cycle de vie de l'identité (enrôlement, auth, révocation, suspension) | ✅ Couvert | `routes/operators.py`, `routes/subjects.py`, `security/deps.py` | `test_operators.py`, `test_auth_attacks.py` |
| **E11** | Catégories de données, localisation, conservation | ✅ Couvert | `RG-05` documenté, SQLite locale, `tmpfs` ; purge manuelle V1 | `05_securite_donnees.md` (§5.2) |
| **E12** | Loi 09-08, CNDP, nécessité et proportionnalité | ⚠️ Partiel (acad.) | Analyse prudente + points `❓` à confirmer auprès de la CNDP | `02_juridique_ethique.md` |
| **E13** | API REST : enrôlement, 1:1, 1:N, scores, décision | ✅ Couvert | OpenAPI `/openapi.json`, `docs/api.md` | `test_matching.py`, `frontend/src/api/contracts.test.js` |
| **E14** | Cycle de vie des références (consultation, MAJ, révocation, suppression) | ✅ Couvert | `GET/POST/PUT/DELETE /subjects`, `POST /subjects/{id}/revoke` | `test_subjects.py` |
| **E15** | RBAC | ✅ Couvert | `security/rbac.py` (`PERMISSIONS`, refus par défaut) | `test_rbac_exhaustive.py` (`app/security` 96,1 %) |
| **E16** | Protection anti-rejeu | ✅ Couvert | `security/challenge.py`, `security/replay.py` (nonce atomique ±60 s) | `test_replay_signatures.py` (`409`), `test_replay.py` |
| **E17** | Journalisation des événements essentiels | ✅ Couvert | `audit/` + `core/audit_port.py` | `test_audit_wiring.py`, `test_audit_event_names.py` |
| **E18** | Refus d'accès, erreurs d'acquisition, situations dégradées | ✅ Couvert | `api/biometric_errors.py`, `core/errors.py` | T21.5 (`8` erreurs `422`, `0` fuite) |
| **E19** | Méthode alternative non biométrique | ⚠️ Partiel | Mot de passe + TOTP actifs ; mode dégradé réduit (`degraded=False` V1) | `docs/security.md` (à finaliser en V2) |
| **E20** | Séparation brut/descripteurs, chiffrement, TLS, suppression | ✅ Couvert | `storage/crypto.py`, `proxy/Caddyfile`, `tmpfs`, `DELETE` | `test_storage_plaintext.py`, `docs/evidence/tls_check.txt` |
| **E21** | Auditabilité, gouvernance (`AUDITOR` + chaîne) | ✅ Couvert | `routes/audit.py`, `audit/verify.py`, rôle `AUDITOR` séparé | `test_audit_routes.py`, `backend/tests/unit/audit/*` (`98,0 %`) |
| **E22** | Architecture modulaire, API REST, séparation des couches | ✅ Couvert | `api`, `security`, `biometrics`, `decision`, `storage`, `audit`, `core` | `docs/architecture.md`, `03_architecture_confiance.md` |
| **E23** | Frontend React fonctionnel | ✅ Couvert | `frontend/src/` (8 pages, WebCrypto, garde anti-mock Docker) | `vitest run` (`16` fichiers / `41` tests), `docs/evidence/integration/` |
| **E24** | FAR, FRR, EER, seuils, biais, robustesse, limites | ⚠️ Partiel | Pipeline reproductible complet ; mais TEST très petit (`n=4`), 1:N `N/A`, biais sans métadonnées | `eval/results/test/summary.json`, `06_evaluation_validation.md` |
| **E25** | Packaging zip, code, README, rapport, présentation | 🔄 En cours | `README.md`, `docs/rapport/` (T23) ; packaging final T25 | `README.md`, `docs/tests.md` |
| **E26** | Rapport : matrice, PIA simplifiée, synthèse d'audit, risques résiduels | ✅ Couvert | `docs/rapport/05_securite_donnees.md` et `07_conformite_audit.md` | Présent document |
| **E27** | Équipe de 4, Git, PR, CI, Security by Design | ✅ Couvert | Branches `feat/`/`docs/`, `.github/workflows/ci.yml`, `bandit`/`ruff` | Historique Git, `docs/evidence/static_analysis.txt` |
| **E28** | Backend = cœur ; chaîne de confiance vérifiable | ✅ Couvert | Priorité à la sécurité, au chiffrement, à l'anti-rejeu et à l'audit | `524 passed`, `91 %` couv. globale |

## 7.2 Synthèse d'audit et constats

- **Points forts vérifiés :**
  - Séparation claire des responsabilités (`biometrics`, `security`, `decision`, `storage`, `audit`).
  - Couverture solide sur les modules critiques (`security` **96,1 %**, `decision` **91,0 %**, `audit` **98,0 %**, `storage` **97,4 %**, `services` **100 %**).
  - Preuves reproductibles : `eval/freeze_guard.py` (SHA-256) + règle `.gitattributes` LF cross-plateforme, `0` fuite détectée sur `629` littéraux interdits en T21.5.
  - Intégration front/back sécurisée (jetons en mémoire uniquement, clé ECDSA non exportable, build Docker bloquant le mode mock).
- **Écarts / points de vigilance corrigés ou ouverts :**
  - `test_audit_routes.py` et `backend/tests/unit/audit/*` avaient été supprimés silencieusement lors d'un merge (PR #28) puis restaurés sur `docs/T22-documentation`.
  - `scripts/smoke_e2e.py` vérifiait encore l'ancien schéma 1:N T20 ; aligné sur le contrat M2 (`query_id` + `candidates[i].decision_id`).
  - `pip-audit` dans `docs/evidence/static_analysis.txt` a une sortie vide (`❓` à relancer pour preuve complète).
  - `smoke_e2e.py` et le build Docker `--build-arg INSTALL_FACE=true` restent à rejouer contre une stack live (T22.6 / T24).

## 7.3 Risques résiduels

| # | Risque résiduel | Gravité | Pourquoi il subsiste en V1 | Action cible |
|---|---|---|---|---|
| **RR-1** | Absence de *liveness* / anti-spoofing physique | Élevée | Reporté en V2 (`F-41`) | V2 : détection de présentation passive + évaluation dédiée |
| **RR-2** | Clés stockées localement (`secrets/dev/*.key`) | Élevée | Pas de HSM/Vault en V1 (`F-43`) | V3 : coffre de clés (Vault/HSM) + rotation automatisée |
| **RR-3** | Mode dégradé V1 désactivé (`degraded = False`) | Moyenne | Simplification V1 pour débloquer l'intégration | V2 : `POST /auth/biometric` + privilèges réduits effectifs |
| **RR-4** | Déchiffrement des gabarits en mémoire lors du 1:N | Moyenne | Balayage linéaire simple sur petite galerie | V2/V3 : indexation sécurisée / gabarits révocables |
| **RR-5** | Rejet qualité massif des empreintes (`114/120` sur `test`) et latence bimodale (`4,13–5,12 s`) | Élevée | Contrôle `FP_LOW_CONTRAST` très strict + coût SIFT | V2 : recalibration qualité empreinte + optimisation extraction |
| **RR-6** | Validité statistique insuffisante (`n=4` TEST, `REVIEW` = 1 ULP, biais non mesurés) | Élevée | Jeux publics réduits et sans métadonnées démographiques | V2 : jeux plus larges, représentatifs et métadonnées explicites |
| **RR-7** | Absence de mini-PKI X.509 / mTLS | Moyenne | Option clé publique + défi retenue en V1 | V2 : CA interne, certificats opérateurs et mTLS (`F-42`) |
| **RR-8** | Cadre juridique et autorisation CNDP non engagés | Critique (hors acad.) | Prototype académique uniquement | Préalable absolu avant tout déploiement réel |

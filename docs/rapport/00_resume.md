# Résumé exécutif

**Projet :** Plateforme biométrique multimodale de confiance numérique (V1 — Prototype académique)
**Établissement :** ENSET Mohammedia — Université Hassan II de Casablanca
**Module :** Biométrie et Confiance Numérique
**Équipe :** M1 (Sécurité & socle), M2 (Visage & API), M3 (Empreintes, fusion & évaluation), M4 (Frontend & conformité)
**Branche :** `docs/T23-report`

> **Avertissement :** ce document porte exclusivement sur un **prototype académique expérimental** alimenté par des jeux de données publics locaux (`LFW`, `FVC Set B`). Il n'utilise aucune donnée biométrique de victimes réelles, n'est pas destiné à un déploiement opérationnel et **ne revendique aucune conformité juridique** (notamment vis-à-vis de la loi marocaine n° 09-08).

---

## 1. Objet du rapport

Ce rapport présente la conception, l'implémentation, l'évaluation expérimentale et l'analyse de confiance numérique d'un prototype d'**accès biométrique multimodal sécurisé à un registre d'identification de victimes de catastrophes naturelles**.

L'objectif prioritaire du projet n'est pas la complexité algorithmique, mais une **chaîne de confiance numérique démontrable et vérifiable** couvrant l'authentification des opérateurs, le contrôle d'accès, la preuve cryptographique anti-rejeu, le chiffrement des références, l'intégrité des décisions et la traçabilité.

## 2. Synthèse des choix techniques

| Dimension | Choix V1 implémenté |
|---|---|
| Architecture | Monolithe modulaire conteneurisé (`Caddy` TLS + `React/Vite` + `FastAPI` + `SQLite`) |
| Modalités biométriques | Visage (`InsightFace buffalo_l` / ArcFace 512-d) + empreinte digitale (`OpenCV`, repli **SIFT + RANSAC**) |
| Fusion & décision | Normalisation min-max + somme pondérée (`w_face=0.65`, `w_fp=0.35`), 3 zones (`ACCEPT` / `REVIEW` / `REJECT`), **validation humaine obligatoire** |
| Sécurité & confiance | Argon2id + TOTP, JWT (15 min / refresh 8 h rotatif), RBAC centralisé, défi ECDSA P-256 WebCrypto anti-rejeu, chiffrement enveloppe AES-256-GCM (DEK/KEK), pseudonymisation HMAC-SHA256, décisions signées HMAC, journal d'audit append-only chaîné SHA-256, TLS 1.2/1.3 |
| Qualité & tests | Backend : `524 passed, 1 skipped` (`91 %` de couverture totale ; `security` `96,1 %`, `decision` `91,0 %`, `audit` `98,0 %`) · Frontend : `16 fichiers / 41 tests passés` (`vitest`) |

## 3. Résultats expérimentaux clés (source : `eval/results/test/summary.json`)

- **Gel T21.1 :** poids (`0.65` / `0.35`), bornes min-max et seuils (`t_low=0.43517487228837165`, `t_high=0.4351748722883717`, `delta=0.05` provisoire) calibrés exclusivement sur `dev` (`78` paires : `11` genuines, `67` imposteurs) puis figés par SHA-256 avant l'exécution `test`.
- **Effectif TEST valide :** `4` échantillons (`2` sujets, `3` paires genuines, `3` paires imposteurs) sur `120` échantillons TEST tentés (`116` exclus, dont `114` empreintes rejetées pour `FP_LOW_CONTRAST`).
- **Vérification 1:1 (chiffres descriptifs uniquement) :**
  - Visage : `EER = 0.000000`, `AUC = 1.000000`.
  - Empreinte : `EER = 0.250000`, `AUC = 0.833333`.
  - Fusion : `EER = 0.000000`, `AUC = 1.000000` (gain d'EER vs meilleure modalité seule : `0.000000`).
- **Identification 1:N sur TEST :** indisponible (`available: false`, effectif insuffisant).
- **Cohérence API / hors ligne & fuite (T21.5) :** `16/16` requêtes cohérentes (écart max `0.0`), `28` réponses scannées / `629` littéraux interdits / `0` violation.
- **Latence (en processus via `TestClient`, sonde mono-modale visage, `502` réf. actives dont `500` synthétiques) :** `/verify` médiane `0.610065 s`, `/identify` médiane `0.693423 s` ; profil bimodal informatif hors cible (`4.130004 s` / `5.120989 s`).

## 4. Structure du rapport

1. [`01_cas_usage.md`](01_cas_usage.md) — Contexte, reformulation à deux niveaux, acteurs, scénarios et comparaison avec les alternatives non biométriques.
2. [`02_juridique_ethique.md`](02_juridique_ethique.md) — Analyse juridique prudente (loi n° 09-08, délibérations CNDP) et considérations éthiques.
3. [`03_architecture_confiance.md`](03_architecture_confiance.md) — Architecture réelle, chaîne de confiance, frontières et choix V1/V2.
4. [`04_pipeline_biometrique.md`](04_pipeline_biometrique.md) — Pipelines visage et empreinte, fusion, décision à trois zones et limites.
5. [`05_securite_donnees.md`](05_securite_donnees.md) — Analyse STRIDE (`T1`–`T13`), Privacy by Design/Default, politique de conservation et PIA simplifiée.
6. [`06_evaluation_validation.md`](06_evaluation_validation.md) — Résultats complets sourcés depuis `eval/results/test/summary.json`, robustesse, biais, attaque mono-modalité et tests de sécurité.
7. [`07_conformite_audit.md`](07_conformite_audit.md) — Matrice exigences `E1`–`E28` → contrôles → preuves, synthèse d'audit et risques résiduels.
8. [`08_limites_perspectives.md`](08_limites_perspectives.md) — Limites techniques, fonctionnelles, juridiques, organisationnelles et feuille de route V2/V3.

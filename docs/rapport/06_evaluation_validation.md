# 6. Évaluation expérimentale et validation

> **Source unique de vérité :** tous les chiffres biométriques, de robustesse, de biais, d'attaque mono-modalité, de cohérence API et de latence ci-dessous proviennent **exclusivement** de [`eval/results/test/summary.json`](../../eval/results/test/summary.json) (généré en T21 après gel T21.1). Les figures associées sont dans `eval/results/test/figures/`.

---

## 6.1 Protocole, jeux de données et gel T21.1

- **Manifeste local (`eval/subjects.csv`, ignoré par Git) :** `60` sujets chimériques (`dev=30`, `test=30`), graine `42`, aucun chevauchement d'identité entre `dev` et `test`.
- **Sources :** visage `LFW (lfw_funneled)` ; empreinte `FVC 2000/2002/2004 Set B` ; `SOCOFing` absent localement (`available: false`, `entries_detected: 0`).
- **Calibration sur `dev` uniquement (`eval/results/threshold_calibration.json`) :** `78` paires (`11` genuines, `67` imposteurs), résolution FAR `0.014925373134328358`, résolution FRR `0.09090909090909091`, cibles demandées `0.01` / `0.01` relevées aux résolutions empiriques.
- **Paramètres gelés (T21.1, `frozen: true`) :**
  - `backend/config/fusion.json` (`dev-tuned-2026-12-18`, SHA-256 `5db7075ac6189c198943b446b40d641523f1b37ffcc9fe1f8081da6b5470de65`) : poids `face=0.65`, `fingerprint=0.35` ; bornes visage `[-0.12879714531549702, 0.780049906986455]`, empreinte `[0.0, 0.05]`.
  - `backend/config/thresholds.json` (`dev-calibrated-2026-12-18`, SHA-256 `2635b2491f1b601a716920671c27d8a313866c25159284a1b6556969c1f718f8`) : `t_low=0.43517487228837165`, `t_high=0.4351748722883717`, `delta=0.05` (`delta_provisional: true`), `single_modality_bump=0.1`.
  - Bande `REVIEW` : largeur `5.551115123125783e-17` (`1.0` ULP, `effectively_empty: true`).
- **Effectif TEST :** `120` échantillons tentés, `116` exclus par le contrôle qualité de base (`face` : `FACE_BLURRY=1`, `FACE_MULTIPLE=20`, `FACE_NONE=2`, `FACE_TOO_SMALL=5` ; `fingerprint` : `FP_LOW_CONTRAST=114`), **`4` échantillons valides** (`2` sujets, `3` paires genuines, `3` paires imposteurs).

## 6.2 Vérification 1:1 et comparaison des modalités

À `t_high = 0.4351748722883717` et `far_target_effective = 0.014925373134328358` :

| Modalité | EER | AUC | FAR à `t_high` | FRR à `t_high` | FRR à FAR cible |
|---|---:|---:|---:|---:|---:|
| **Visage** | `0.000000` | `1.000000` | `0.000000` | `0.666667` | `0.000000` |
| **Empreinte** | `0.250000` | `0.833333` | `0.000000` | `1.000000` | `0.328358` |
| **Fusion** | `0.000000` | `1.000000` | `0.000000` | `0.333333` | `0.000000` |

- **Apport de la fusion vs meilleure modalité seule (`face`) :** différence absolue d'EER = **`0.0`** (aucun gain d'EER démontré sur TEST ; réduction relative vs empreinte seule : `1.0`).
- **Intervalles de confiance (bootstrap par sujet, `1000` tirages, graine `42`) :** `494` tirages valides, `506` indéfinis (`2` sujets rééchantillonnés) → **aucun intervalle rapporté** (`confidence_intervals_reported: false`).
- **Identification 1:N sur TEST :** `available: false` (effectif insuffisant : chaque sujet doit disposer d'au moins deux échantillons valides et contigus). Aucun CMC, FNIR ni FPIR TEST n'est publié.
- **Prudence obligatoire :** les sujets sont **chimériques** (indépendance artificielle pouvant surestimer un gain de fusion) et chaque erreur sur `3` paires pèse `33,3 %`. Ces valeurs sont purement descriptives.

## 6.3 Robustesse aux dégradations (simulées en mémoire)

- `22` conditions évaluées (`1` baseline + `21` dégradations : flou, bruit gaussien, occultation partielle, JPEG basse qualité pour le visage ; recadrage, bruit gaussien, rotation pour l'empreinte).
- `12` conditions disposent de paires G/I suffisantes ; `10` conditions ont un EER indisponible (`N/A` / `null` dans `summary.json`) après rejet qualité :
  - **Visage :** flou gaussien (`sigma 1.5/3/6`), bruit fort (`sigma 60`), occultation (`0.20`/`0.35`) entraînent `4/4` rejets (`FACE_BLURRY` ou `FACE_NONE`).
  - **Empreinte :** bruit fort (`sigma 40`) et rotations (`5°/15°/30°`) font chuter l'effectif valide sous le minimum nécessaire pour estimer l'EER.
- Les dégradations sont synthétiques en mémoire (aucune image altérée écrite sur disque ; `SOCOFing` non évalué car absent).

## 6.4 Analyse de biais par sous-groupes

- `subgroups_available: false`, `dimensions_detected: 0`, `dimensions_analyzed: 0`.
- Le manifeste ne contient que `subject_id`, `split`, `face_paths` et `finger_paths` (aucun fichier `subject_metadata.csv`, aucune métadonnée démographique LFW/FVC).
- **Aucun attribut n'est inféré** à partir des noms ou chemins. **`absence_of_data_is_not_absence_of_bias: true` :** l'absence de métadonnées ne prouve en aucun cas l'absence de biais.

## 6.5 Scénario d'attaque mono-modalité (T21.7)

Mesure au niveau des scores par produit cartésien (graine `42`, réglage gelé `w_face=0.65`, `w_fingerprint=0.35`) — **ne simule pas le spoofing physique / liveness** :

| Scénario | Essais | `ACCEPT` | `REVIEW` | `REJECT` | Taux d'acceptation |
|---|---:|---:|---:|---:|---:|
| Visage authentique + empreinte imposteur | `9` | `0` | `0` | `9` | `0.000000` |
| Visage imposteur + empreinte authentique | `9` | `0` | `0` | `9` | `0.000000` |
| Référence : deux modalités authentiques | `3` | `2` | `0` | `1` | `0.666667` |
| Référence : deux modalités imposteurs | `3` | `0` | `0` | `3` | `0.000000` |

## 6.6 Cohérence API / hors ligne, absence de fuite et latence (T21.5)

- **Cohérence API / hors ligne :** `16/16` requêtes réussies cohérentes, écart absolu maximal `0.0` (tolérance `1e-05`) ; recoupement `scores_test.csv` : `4` paires uniques sur `6`, `0` écart ; mono-modalité : `8/8` requêtes cohérentes.
- **Erreurs d'acquisition :** `28` sondes exécutées (`20` `/verify`, `8` `/identify`), `8` erreurs `422` (`FACE_DECODE_ERROR: 2`, `FACE_NONE: 1`, `FP_DECODE_ERROR: 2`, `FP_LOW_CONTRAST: 1`, `PROBE_MISSING: 2`), `0` décision créée en échec, `0` écart de message générique.
- **Absence de fuite :** `28` réponses scannées, `629` littéraux interdits vérifiés, **`0` violation**.
- **Latence** (en processus via `TestClient` ASGI, `ENV=test` + `challenge_stub`, hors réseau/TLS/défi crypto réel ; `502` références actives dont `500` synthétiques dupliquées, graine `20261219`) :
  - `/verify` (`face_only`, `20` mesures) : médiane `0.610065 s`, p95 `0.645287 s`, max `0.650202 s` (cible `< 3.0 s` : `passed: true`).
  - `/identify` (`face_only`, `5` mesures) : médiane `0.693423 s`, p95 `0.711245 s`, max `0.711906 s` (cible `< 5.0 s` : `passed: true`).
  - **Profil bimodal informatif** (`1` mesure, hors cible) : `/verify` `4.130004 s`, `/identify` `5.120989 s` (coût ajouté par l'extraction d'empreinte).

## 6.7 Tests de sécurité et qualité logicielle (hors biométrie)

Synthèse détaillée dans [`docs/tests.md`](../tests.md) :
- **Backend (`pytest -q`, `backend\.venv`, 2026-12-19) :** `524 passed, 1 skipped`, `2` warnings (`62.98 s`).
- **Couverture (`pytest --cov=app`, 2026-12-19) :** **`91 %`** au total (`security` `96,1 %`, `decision` `91,0 %`, `audit` `98,0 %`, `storage` `97,4 %`, `services` `100,0 %`, `core` `91,3 %`, `api` `90,2 %`, `biometrics` `87,5 %`).
- **Frontend (`vitest run`, 2026-12-19) :** `16` fichiers / `41` tests passés.
- **Analyse statique archivée (`docs/evidence/static_analysis.txt`) :** `ruff` propre ; `bandit` `No issues identified` (`1` Low / `0` Medium / `0` High) ; section `pip-audit` archivée **vide** (`❓` à relancer avec `pip-audit -r backend/requirements.txt`).
- **Contrôles TLS (`docs/evidence/tls_check.txt`) :** redirection HTTP→HTTPS `308`, en-têtes sécurité présents, TLS `1.1` refusé, en-tête `Server` absent.

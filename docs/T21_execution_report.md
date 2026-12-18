# Rapport d'exécution T21 — Évaluation finale

Ce document retrace l'exécution réelle des sous-tâches T21.1 à T21.10. Chaque
section distingue les commandes exécutées, les résultats obtenus et les
limites. La source de vérité des chiffres expérimentaux finaux est
`eval/results/summary.json`.

## T21.1 — Gel des paramètres

- **Objectif** : vérifier et figer les paramètres DEV avant toute mesure TEST.
- **État initial** : branche `feat/T21-final-evaluation`, calibration DEV
  fusionnée dans `origin/main` via la PR #48 (`ae677a3`) ; ancien tag
  `eval-freeze` présent sur `origin` et pointant vers `c593cc3`.
- **Décisions** :
  - avancement rapide de la branche de travail sur `origin/main` (`ae677a3`)
    sans modification de `main` local ni réécriture d'historique ;
  - création du tag annoté `eval-freeze-dev-calibrated-2026-12-18` sur
    `ae677a3` (commit de `main` contenant les paramètres) et push du tag ;
  - conservation stricte de l'ancien tag `eval-freeze` (`c593cc3`).
- **Vérifications** :
  - `fusion.json` : version `dev-tuned-2026-12-18`, `provisional: false`,
    SHA-256 `5db7075ac6189c198943b446b40d641523f1b37ffcc9fe1f8081da6b5470de65` ;
  - `thresholds.json` : version `dev-calibrated-2026-12-18`,
    `provisional: false`, SHA-256
    `2635b2491f1b601a716920671c27d8a313866c25159284a1b6556969c1f718f8` ;
  - `tune_fusion.py` et `calibrate_thresholds.py` refusent tout split autre que
    `dev`.
- **Documentation produite** : `docs/eval_freeze.md`.
- **Limites** : `delta = 0.05` reste provisoire ; faible effectif DEV
  (13 échantillons valides, 78 paires).
- **Commit** : `chore(eval): freeze fusion and threshold parameters before test run (T21)`.
- **État** : validé.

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

## T21.2 — Exécution sur TEST avec paramètres gelés

- **Objectif** : exécuter l'évaluation TEST uniquement avec les paramètres
  figés en T21.1, sans réglage de poids, sans calibration de seuils et sans
  recalcul de normalisation, puis vérifier la reproductibilité.
- **État initial** : `eval.run_all --split dev` existait pour DEV ;
  `run_all` refusait `test`, `plots` et `identification` n'avaient pas de
  garde de gel, et aucun calcul de métriques de vérification TEST n'existait.
- **Implémentation** :
  - `eval/freeze_guard.py` centralise les chemins TEST et les SHA-256 attendus
    des configurations (`fusion.json`
    `5db7075ac6189c198943b446b40d641523f1b37ffcc9fe1f8081da6b5470de65`,
    `thresholds.json`
    `2635b2491f1b601a716920671c27d8a313866c25159284a1b6556969c1f718f8`),
    vérifie l'égalité exacte des fichiers, les versions figées et l'absence de
    statut provisoire. Toute modification après le gel lève une erreur avant
    l'exécution des étapes.
  - `eval/run_all.py` ajoute `--frozen` et un chemin TEST à quatre étapes
    uniquement : `compute_scores`, `plots`, `identification`,
    `test_evaluation`. Aucune étape `tune_fusion` ni `calibrate_thresholds`
    n'est présente. Les sorties sont isolées sous `eval/results/test/` ;
    `--frozen` est refusé sur `dev`, et `test` sans `--frozen` est refusé.
  - `eval/compute_scores.py` accepte `--results-dir` pour écrire
    `scores_test.csv` et `exclusions_test.json` dans le dossier TEST sans
    toucher aux sorties DEV. `eval/plots.py` et `eval/identification.py`
    acceptent `--frozen` et valident le gel ; `identification` n'accepte
    `test` qu'avec `--frozen`.
  - `eval/metrics.py` ajoute `roc_auc` (demi-crédit pour les ex æquo).
    `eval/test_evaluation.py` charge et valide le CSV canonique
    `scores_test.csv`, recalcule la fusion avec les paramètres figés et écrit
    `metrics_test.json` (EER, AUC, FAR/FRR à `t_high`, FRR à la FAR cible
    effective `0.014925373134328358` issue des métadonnées de calibration DEV).
  - `eval/identification.py` écrit un rapport `available: false` explicite
    lorsque l'effectif TEST est insuffisant pour une identification 1:N,
    au lieu d'échouer ou de fabriquer des métriques.
  - `.gitignore` ignore `eval/results/**/scores_*.csv` et
    `eval/results/**/cache/`.
- **Fichiers créés** : `eval/freeze_guard.py`, `eval/test_evaluation.py`,
  `backend/tests/biometrics/test_eval_frozen.py`.
- **Fichiers modifiés** : `.gitignore`, `eval/metrics.py`,
  `eval/compute_scores.py`, `eval/plots.py`, `eval/identification.py`,
  `eval/run_all.py`, `eval/README.md`,
  `backend/tests/biometrics/test_eval_metrics.py`,
  `backend/tests/biometrics/test_eval_run_all.py`,
  `backend/tests/biometrics/test_identification.py`,
  `docs/T21_execution_report.md`.
- **Décisions techniques** :
  - validation par empreintes SHA-256 plutôt que par simple comparaison de
    champs : toute altération, même minime, est refusée avant lecture TEST ;
  - nommage canonique `scores_test.csv` et dossier dédié
    `eval/results/test/` pour empêcher l'écrasement des sorties DEV ;
  - le refus de tuning sur TEST est structurel (aucune commande de réglage
    construite dans le chemin TEST) et testé.
- **Erreurs rencontrées et corrections** :
  - deux tests synthétiques T21.2 échouaient : `fp_score=0.1` était écrêté à 1
    par la borne figée `fp_max=0.05`, et l'attendu AUC d'un jeu avec ex æquo
    était erroné (`0.625` et non `0.875`). Les fixtures ont été rendues
    compatibles avec les bornes gelées et l'attendu corrigé ;
  - au premier lancement réel, l'import du garde de gel échouait depuis la
    racine (`ModuleNotFoundError: app`) car le dossier `backend` n'était pas
    ajouté au `sys.path` du garde ; le chemin backend a été inséré dans
    `freeze_guard.py`, puis les imports ont été nettoyés avec Ruff ;
  - premier run réel : l'étape d'identification échouait sur l'effectif TEST.
    Le run TEST a été adapté pour consigner une indisponibilité explicite
    (`identification_test.json`, `available: false`) au lieu d'un échec, sans
    modifier les paramètres ni les données.
- **Commandes exécutées** :
  - `PYTHONPATH=. .venv/Scripts/python.exe -m pytest tests/biometrics/test_eval_run_all.py tests/biometrics/test_eval_frozen.py tests/biometrics/test_identification.py tests/biometrics/test_eval_metrics.py tests/biometrics/test_eval_plots.py -q`
    depuis `backend` : `36 passed` ;
  - suite backend complète depuis `backend` :
    `456 passed, 5 skipped, 3 warnings` ;
  - `ruff check` ciblé racine : `All checks passed!` ;
  - `PYTHONPATH=backend:. backend/.venv/Scripts/python.exe -m eval.run_all --split test --frozen`
    exécuté deux fois : succès, empreintes identiques.
- **Résultats réels TEST** (sources : `eval/results/test/exclusions_test.json`,
  `metrics_test.json`, `identification_test.json`, `run_summary.json`) :
  - 120 échantillons TEST prévus, 4 éligibles, 116 exclus par les contrôles
    d'acquisition existants : visage `FACE_BLURRY=1`, `FACE_MULTIPLE=20`,
    `FACE_NONE=2`, `FACE_TOO_SMALL=5` ; empreinte `FP_LOW_CONTRAST=114` ;
  - 2 sujets présents dans les scores, 6 paires comparées : 3 genuines et
    3 imposteurs ;
  - visage : EER `0.0`, AUC `1.0`, FAR à `t_high` `0.0`, FRR à `t_high`
    `0.6666666666666666`, FRR à FAR cible `0.0` ;
  - empreinte : EER `0.25`, AUC `0.8333333333333334`, FAR à `t_high` `0.0`,
    FRR à `t_high` `1.0`, FRR à FAR cible `0.3283582089552239` ;
  - fusion : EER `0.0`, AUC `1.0`, FAR à `t_high` `0.0`, FRR à `t_high`
    `0.3333333333333333`, FRR à FAR cible `0.0` ;
  - identification 1:N : indisponible (`available: false`, effectif
    insuffisant : chaque sujet doit avoir au moins deux échantillons valides
    et contigus).
  - empreintes reproductibles : `scores_test.csv`
    `18319b73b017a6227c938224395171cc9fbc30eb07bfb44cba84035f6c70fe23`,
    `metrics_test.json`
    `41e9967ec0f029f008901841ac5f9d7d7bf4d4055fa41a68de49b5a11e14a031`,
    `identification_test.json`
    `ab5ee58e17642d5088588dadd2ab09dcf96287d836e8d0c474ed54a63877c4d9`,
    `exclusions_test.json`
    `2e30862b91accd4376ff8f90b6ca06ca15e3b522941f3a2799935c7f47a1f8ad`,
    figures `roc_test.png`
    `f023946da49e26e0415d8916bb3a8e00851e05392ea756923c2d1276979f8cee`,
    `det_test.png`
    `2c41929b16fcb7c64467e6f84336617b2dcaea0164eb0efd214038b983342bd2`,
    `far_frr_threshold_test.png`
    `afadbfa354bf05230e98c9ace65f61165ef4b35c2ea2b42e3ef86b803ceee520` ;
    les deux exécutions produisent un `run_summary.json` identique.
- **Limites** : l'effectif TEST exploitable est extrêmement réduit
  (4 échantillons, 2 sujets, 6 paires), dominé par les exclusions
  `FP_LOW_CONTRAST` et `FACE_MULTIPLE` du contrôle qualité existant. Les
  chiffres TEST sont donc purement descriptifs, sans valeur de généralisation ;
  aucun paramètre n'a été modifié pour améliorer cet effectif ou les métriques.
- **Commit** : `feat(eval): add frozen test-set run and results (T21)`.
- **État** : validé.

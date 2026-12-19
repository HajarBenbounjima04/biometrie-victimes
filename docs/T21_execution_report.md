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
- **Note T21.3** : l'orchestration TEST est ensuite étendue avec l'étape
  `comparison` ; `run_summary.json` comporte alors cinq étapes et les
  empreintes de `comparison.csv`, `comparison.md` et des figures associées.

## T21.3 — Comparaison visage, empreinte et fusion

- **Objectif** : produire sur TEST gelé la comparaison des trois
  configurations (visage seul, empreinte seule, fusion), avec EER, FAR/FRR à
  `t_high`, FRR à FAR fixé, AUC, gain relatif de fusion et intervalles de
  confiance par bootstrap sujet.
- **État initial** : `metrics_test.json` fournissait les métriques par modalité
  et `plots.py` traçait des courbes séparées ; aucune comparaison tabulaire,
  aucun calcul de gain relatif ni aucun bootstrap n'existaient.
- **Implémentation** :
  - `eval/compare_modalities.py` lit `scores_test.csv` via
    `eval.test_evaluation.load_test_scores` (validation du gel, recalcul de la
    fusion avec la configuration figée) et réutilise `verification_metrics`.
  - Bootstrap non paramétrique par sujet : 1 000 tirages, graine `SEED = 42`.
    Les sujets sont rééchantillonnés avec remise ; une paire genuines d'un
    sujet est répétée selon le nombre de tirages du sujet, une paire
    imposteurs entre deux sujets selon le produit des tirages des deux sujets
    (dépendance des paires partageant un sujet préservée). Les tirages sans
    paire genuines ou sans paire imposteurs sont comptés comme indéfinis.
  - Les intervalles à 95 % (percentiles 2,5 % et 97,5 %) ne sont rapportés que
    si au moins deux sujets contribuent aux paires genuines, au moins deux
    sujets aux paires imposteurs et si au moins 90 % des tirages sont valides.
    Sinon, les colonnes d'intervalle restent vides et le rapport Markdown
    explique la raison, sans fabriquer de précision.
  - `comparison.csv` contient les métriques ponctuelles, les bornes
    d'intervalle éventuelles et les gains relatifs de fusion
    (`eer_gain_vs_face`, `eer_gain_vs_fingerprint`, `eer_gain_vs_best_single`,
    `eer_difference_vs_best_single`). Une réduction relative est `None`/vide
    lorsque l'EER de référence vaut zéro.
  - `comparison.md` est généré avec les mêmes chiffres et un constat explicite
    sur le gain de fusion et les limites.
  - Figures superposées `comparison_roc.png` et `comparison_det.png` dans
    `eval/results/test/figures/`.
  - `eval/run_all.py` ajoute l'étape `comparison` au chemin TEST figé et
    inclut ses sorties dans `run_summary.json`.
- **Fichiers créés** : `eval/compare_modalities.py`,
  `backend/tests/biometrics/test_eval_comparison.py`,
  `eval/results/test/comparison.csv`,
  `eval/results/test/comparison.md`,
  `eval/results/test/figures/comparison_roc.png`,
  `eval/results/test/figures/comparison_det.png`.
- **Fichiers modifiés** : `eval/run_all.py`, `eval/README.md`,
  `backend/tests/biometrics/test_eval_run_all.py`,
  `eval/results/test/run_summary.json`, `docs/T21_execution_report.md`.
- **Choix techniques** : le bootstrap est réalisé au niveau des sujets, pas
  des paires indépendantes ; les paires d'un même sujet restent corrélées ; les
  tirages dégénérés ne sont pas remplacés arbitrairement ; le gain est exprimé
  en réduction relative avec dénominateur nul signalé explicitement.
- **Erreurs rencontrées et corrections** : contrôle Ruff `ISC004` sur des
  concaténations implicites dans le générateur Markdown, corrigé par
  parenthésage ; import `json` inutilisé retiré des tests ; aucun échec
  fonctionnel de test.
- **Commandes exécutées** :
  - `PYTHONPATH=. .venv/Scripts/python.exe -m pytest tests/biometrics/test_eval_comparison.py tests/biometrics/test_eval_run_all.py tests/biometrics/test_eval_frozen.py tests/biometrics/test_identification.py tests/biometrics/test_eval_metrics.py tests/biometrics/test_eval_plots.py -q`
    depuis `backend` : `41 passed` ;
  - `PYTHONPATH=backend:. backend/.venv/Scripts/python.exe -m eval.compare_modalities --scores eval/results/test/scores_test.csv --output-dir eval/results/test --figures-dir eval/results/test/figures` ;
  - `PYTHONPATH=backend:. backend/.venv/Scripts/python.exe -m eval.run_all --split test --frozen`
    exécuté deux fois : `run_summary.json` identique.
- **Résultats réels** (sources : `eval/results/test/comparison.csv`,
  `comparison.md`, `metrics_test.json`) :
  - effectif : 4 échantillons valides, 2 sujets, 3 paires genuines et
    3 paires imposteurs ;
  - visage : EER `0.0`, AUC `1.0`, FAR à `t_high` `0.0`, FRR à `t_high`
    `0.6666666666666666`, FRR à FAR cible `0.0` ;
  - empreinte : EER `0.25`, AUC `0.8333333333333334`, FAR à `t_high` `0.0`,
    FRR à `t_high` `1.0`, FRR à FAR cible `0.3283582089552239` ;
  - fusion : EER `0.0`, AUC `1.0`, FAR à `t_high` `0.0`, FRR à `t_high`
    `0.3333333333333333`, FRR à FAR cible `0.0` ;
  - bootstrap : `494/1000` tirages valides, `506` indéfinis ;
    intervalles de confiance non rapportés car un seul sujet fournit toutes
    les paires genuines (`ci_available: false`) ;
  - gain de fusion : EER fusion `0.0` égale la meilleure modalité seule
    (visage, EER `0.0`) ; réduction relative vs visage indéterminée (EER nulle),
    vs empreinte `1.0`, vs meilleure modalité seule indéterminée (EER de
    référence nulle) ; la fusion n'améliore pas l'EER sur cet échantillon ;
    elle améliore en revanche le FRR à `t_high` (`0.3333` contre `0.6667` pour
    le visage et `1.0` pour l'empreinte) ;
  - empreintes reproductibles : `comparison.csv`
    `8f1decf67ccde817c8d8e5bdec0f9dece162eaa07a0954a733dfb727d7ff76eb`,
    `comparison.md`
    `d4413f1df705f68666587a9145732eb062fcfe67c0b321ec1a0558a508bfd878`,
    `comparison_roc.png`
    `3bd5ba4bb7f8843a79be845b23ea46348c12f59e129056491c2105d05c23e3b3`,
    `comparison_det.png`
    `ce242606b1bea61c9302dfc43206c5c9a5849ccb3163573fe21824a1a253df7b`.
- **Limites** : un seul sujet genuines, effectif minuscule, paires corrélées,
  résolution empirique `1/3` pour les taux ; aucune inférence de généralisation
  ni précision statistique ne peut être tirée. Les résultats ne remettent pas
  en cause le gel et aucun paramètre n'a été ajusté.
- **Commit** : `feat(eval): add modality comparison with bootstrap confidence intervals (T21)`.
- **État** : validé.

## T21.4 — Robustesse sous dégradations d'image

- **Objectif** : mesurer l'effet de dégradations d'image déterministes sur les
  EER visage, empreinte et fusion sur les échantillons TEST gelés, sans
  modifier les images originales ni les paramètres figés.
- **État initial** : aucun module de dégradation ni de robustesse n'existait ;
  les courbes TEST se limitaient aux scores non dégradés.
- **Implémentation** :
  - `eval/degradations.py` décode les images en mémoire, crée une copie
    dégradée et renvoie des octets encodés ; aucun fichier dégradé n'est écrit
    et aucune image originale n'est modifiée.
  - Paramètres fixés avant l'exécution (non ajustés sur TEST) :
    - visage : flou gaussien `sigma = 1.5, 3.0, 6.0` (noyau auto, `sigmaX =
      sigmaY = sigma`) ; bruit gaussien `sigma = 15, 30, 60` niveaux sur
      0–255, ajout arrondi puis borné dans `[0, 255]` ; occultation carrée
      centrée noire (`fill_value = 0`) d'aire `10 %, 20 %, 35 %` ; JPEG basse
      qualité `30, 15, 5` ;
    - empreinte : recadrage centré conservant `85 %, 70 %, 55 %` de chaque
      dimension ; bruit gaussien en niveaux de gris `sigma = 10, 20, 40` ;
      rotation dans le plan de `5, 15, 30` degrés (sens anti-horaire, fond noir,
      dimensions conservées).
  - `eval/robustness.py` applique chaque condition aux 4 échantillons TEST
    valides présents dans `scores_test.csv`. Pour une dégradation visage, le
    gabarit empreinte non dégradé est réutilisé ; inversement pour une
    dégradation empreinte. Chaque échantillon reçoit une graine dérivée
    déterministe (`SHA-256` de la graine de base `42`, modalité, nom, niveau,
    sujet et échantillon, 8 premiers octets modulo `2^32`).
  - Les paires sont formées sur les échantillons dont les deux gabarits
    (dégradé + non dégradé) ont été extraits. Les échecs d'acquisition sont
    comptés par code (`FACE_BLURRY`, `FACE_NONE`, `FP_LOW_CONTRAST`) dans
    `error_counts` ; sans paire genuines ou imposteur, l'EER reste `None`/`N/A`
    et `available: false`.
  - Sorties : `robustness.csv`, `robustness.json`, `robustness.md`,
    `figures/robustness_face.png`, `figures/robustness_fingerprint.png`,
    `figures/robustness_fusion.png`.
  - `eval/run_all.py` ajoute l'étape `robustness` au chemin TEST figé et
    inclut ces sorties dans `run_summary.json`.
  - SOCOFing : absent de `DATA_DIR` (seuls LFW et FVC Set B sont configurés) ;
    aucun altération SOCOFing n'a été mesurée, ce qui est explicite dans
    `robustness.json`.
- **Fichiers créés** : `eval/degradations.py`, `eval/robustness.py`,
  `backend/tests/biometrics/test_eval_degradations.py`,
  `eval/results/test/robustness.csv`, `robustness.json`, `robustness.md`,
  `figures/robustness_face.png`, `figures/robustness_fingerprint.png`,
  `figures/robustness_fusion.png`.
- **Fichiers modifiés** : `eval/run_all.py`,
  `backend/tests/biometrics/test_eval_run_all.py`, `eval/README.md`,
  `eval/results/test/run_summary.json`, `docs/T21_execution_report.md`.
- **Choix techniques** : dégradations en mémoire uniquement ; graine fixe ;
  conditions évaluées uniquement sur les 4 échantillons TEST de base valides
  (les 116 autres sont déjà exclus par le contrôle qualité de base, dont
  `FP_LOW_CONTRAST` et `FACE_MULTIPLE`) ; aucun remplacement des EER
  indisponibles.
- **Erreurs rencontrées et corrections** :
  - le helper de test de bruit empreinte utilisait des tableaux `uint8` et
    débordait lors du modulo 256 (numpy 2) ; converti en `int64` avant calcul ;
  - l'import des services via `backend.app.biometrics...` créait une seconde
    identité de `AcquisitionError` non interceptée à l'exécution ; imports
    normalisés vers `app.biometrics...`, puis relance complète réussie ;
  - corrections Ruff (parenthésage des concaténations, imports inutilisés,
    conversions `int(round(...))` redondantes, types d'exception pour
    arguments de mauvais type).
- **Commandes exécutées** :
  - `PYTHONPATH=. .venv/Scripts/python.exe -m pytest tests/biometrics/test_eval_degradations.py tests/biometrics/test_eval_run_all.py tests/biometrics/test_eval_comparison.py tests/biometrics/test_eval_frozen.py tests/biometrics/test_identification.py tests/biometrics/test_eval_metrics.py tests/biometrics/test_eval_plots.py -q`
    depuis `backend` : `54 passed` ;
  - `PYTHONPATH=backend:. backend/.venv/Scripts/python.exe -m eval.robustness --scores eval/results/test/scores_test.csv --output-dir eval/results/test --figures-dir eval/results/test/figures` ;
  - `PYTHONPATH=backend:. backend/.venv/Scripts/python.exe -m eval.run_all --split test --frozen`
    exécuté deux fois : `run_summary.json` identique.
- **Résultats réels** (sources : `eval/results/test/robustness.json`,
  `robustness.csv`, `robustness.md`) :
  - référence non dégradée : 4 échantillons valides, 3 paires genuines,
    3 paires imposteurs, EER visage `0.0`, empreinte `0.25`, fusion `0.0` ;
  - visage :
    - flou gaussien `1.5` / `3.0` / `6.0` : 0 échantillon valide,
      `FACE_BLURRY: 4` à chaque niveau, EER `N/A` ;
    - bruit gaussien `15` : 4 valides, 3/3 paires, EER visage/fusion `0.0`
      (empreinte `0.25`) ; `30` : 3 valides, 1/2 paires, `FACE_NONE: 1`,
      EER visage/empreinte/fusion `0.0` ; `60` : 0 valide, `FACE_NONE: 4`,
      EER `N/A` ;
    - occultation `10 %` : 4 valides, 3/3 paires, EER visage/fusion `0.0`
      (empreinte `0.25`) ; `20 %` et `35 %` : 0 valide, `FACE_NONE: 4`,
      EER `N/A` ;
    - JPEG qualité `30` et `15` : 4 valides, 3/3 paires, EER visage/fusion
      `0.0` (empreinte `0.25`) ; qualité `5` : 3 valides, 1/2 paires,
      `FACE_NONE: 1`, EER visage/empreinte/fusion `0.0` ;
  - empreinte :
    - recadrage `0.85` : 4 valides, 3/3 paires, EER empreinte `0.3333333333333333`
      (visage/fusion `0.0`) ; `0.70` : idem ; `0.55` : EER empreinte `0.5` ;
    - bruit gaussien `10` : 3 valides, 1/2 paires, `FP_LOW_CONTRAST: 1`,
      EER empreinte `0.5` (visage/fusion `0.0`) ; `20` : 3 valides, 1/2 paires,
      `FP_LOW_CONTRAST: 1`, EER empreinte `0.0` ; `40` : 2 valides, 0/1 paires,
      `FP_LOW_CONTRAST: 2`, EER `N/A` ;
    - rotation `5°` et `15°` : 2 valides, 0/1 paires, `FP_LOW_CONTRAST: 2`,
      EER `N/A` ; `30°` : 1 valide, 0/0 paire, `FP_LOW_CONTRAST: 3`, EER `N/A` ;
  - empreintes reproductibles : `robustness.csv`
    `4290733e53f2a220102616a4233d67703adcc9f1ce4caa34d7b8821c7e123c34`,
    `robustness.json`
    `bb41fc96c584dd08d47f64577ae0df2dd4fdc6192e2a4c2d857bbd47b71b5bc1`,
    `robustness.md`
    `a3b800f1215c5b43119fdb08826f7bd0e8bfe7907573df55b255c059d049b98e`,
    `robustness_face.png`
    `c5b1ded18718511759264682afdeec39302bebbe4beb1140669bed64db989941`,
    `robustness_fingerprint.png`
    `373e647f3814671871140a4192f9aa68ce95dcf30dc09430b181dca84171fed8`,
    `robustness_fusion.png`
    `a52ba0e484232fcf04b0eccfb665025c990ce9ed0bb2f4b5821d6accf141cca6`.
- **Limites** : 4 échantillons seulement, 2 sujets, résolution grossière des
  EER (`0.0`, `0.25`, `0.333`, `0.5`) ; 10 des 21 conditions dégradées n'ont
  pas assez d'échantillons appariés pour calculer un EER ; les dégradations
  sont synthétiques et ne remplacent pas des altérations réelles ; SOCOFing
  absent localement ; aucun intervalle de confiance ; aucun réglage n'a été
  effectué sur TEST et le gel reste intact.
- **Commit** : `feat(eval): add robustness evaluation under image degradations (T21)`.
- **État** : validé.

## T21.5 — Validation API, absence de fuite et latence

- **Objectif** : vérifier la cohérence des réponses `/verify` et `/identify`
  avec les calculs hors ligne, couvrir les erreurs d'acquisition et la
  mono-modalité, contrôler l'absence de fuite de données biométriques et
  mesurer la latence 1:1 et 1:N face aux cibles `< 3 s` et `< 5 s`.
- **État initial** : les routes et services M1/M2/M3 existaient, mais aucun
  script d'évaluation API isolé ni rapport agrégé de cohérence/latence n'était
  disponible ; le backend n'était pas testé contre les scores TEST gelés.
- **Implémentation** :
  - `eval/api_consistency.py` s'exécute dans un processus dédié (refuse si
    `app.core.db` est déjà importé), force `ENV=test`, `CHALLENGE_STUB=true`,
    `ALLOWED_ORIGINS` et une `DATABASE_URL` SQLite temporaire dans un dossier
    supprimé à la fin ; les clés sont générées en mémoire par le mode test et
    le `.env` racine n'est pas chargé (clés/URL non écrasées par ses valeurs).
  - validation préalable du gel T21.1 (`validate_frozen_configs`, empreintes
    `fusion.json` et `thresholds.json`), création d'un opérateur `IDENTIFIER`
    temporaire et d'un jeton d'accès ; les gabarits TEST valides (4
    échantillons, 2 sujets) sont extraits des images réelles puis stockés
    chiffrés dans la base temporaire.
  - 28 sondes : 20 `/verify` (12 succès bimodaux et mono-modaux, 8 rejets) et
    8 `/identify` (4 succès, 4 rejets). Les succès sont comparés au calcul
    hors ligne direct (`extract_template`, `compare`, `fuse_scores`,
    `decide`, `rank_candidates`) avec tolérance `1e-5` ; les paires présentes
    dans `scores_test.csv` sont recoupées. Les rejets couvrent sujet inconnu
    (404), `PROBE_MISSING`, `FACE_DECODE_ERROR`, `FACE_NONE`,
    `FP_DECODE_ERROR`, `FP_LOW_CONTRAST`, requête non authentifiée (401) et
    `top_k=21` (422) ; chaque erreur d'acquisition renvoie le message générique
    mappé et aucune requête en échec ne crée de décision.
  - Chaque réponse est scannée : clés interdites (`embedding`, `template`,
    `ciphertext`, chemins, etc.), littéraux interdits (629 identifiants,
    chemins, noms et dossiers d'images TEST), fragments techniques et jetons
    longs (`>= 128` caractères). Aucun pseudonyme, chemin, gabarit ni score
    brut n'est écrit dans les rapports.
  - Latence : 500 gabarits synthétiques dupliqués explicitement non
    biométriques (graine `20261219`, vecteur visage aléatoire normalisé et
    descripteurs d'empreinte aléatoires) ajoutés aux 2 références TEST, soit
    502 références actives. Préchauffage d'un appel, puis 20 mesures `/verify`
    et 5 mesures `/identify` sur sonde mono-modale visage ; profil bimodal
    mesuré une fois à titre informatif hors cible.
  - Sorties : `eval/results/test/api_consistency.json` et
    `eval/results/test/api_consistency.md`.
  - Tests : `backend/tests/biometrics/test_eval_api_consistency.py` couvre
    quantiles/limites de latence, détection de fuites (clés, littéraux,
    en-têtes, jetons, détails techniques), comparaison des payloads `/verify`
    et `/identify`, déterminisme des gabarits synthétiques et garde de
    processus dédié.
- **Fichiers créés** : `eval/api_consistency.py`,
  `backend/tests/biometrics/test_eval_api_consistency.py`,
  `eval/results/test/api_consistency.json`,
  `eval/results/test/api_consistency.md`.
- **Fichiers modifiés** : `eval/README.md`, `docs/T21_execution_report.md`.
- **Choix techniques** : base temporaire et clés aléatoires en mémoire pour ne
  jamais toucher la base de production ; `Settings.model_config["env_file"]`
  neutralisé après import de `app.core.config` pour éviter le parsing du
  `.env` local (`ALLOWED_ORIGINS` non JSON) ; sonde de latence mono-modale
  visage, car l'extraction d'empreinte du module M2 figé coûte environ `3,5 s`
  sur ce poste.
- **Erreurs rencontrées et corrections** :
  - import initial sans `backend` dans `sys.path` (ajout de `BACKEND_DIR`) ;
  - `SettingsError` sur `ALLOWED_ORIGINS` du `.env` racine : neutralisation du
    chargement du fichier `.env` dans le processus isolé ;
  - assertion erronée de sonde bimodale sur les sondes mono-modales, puis codes
    attendus d'authentification manquante corrigés de `403` à `401` ;
  - recoupement `scores_test.csv` limité aux modalités présentes dans la
    sonde, pour ne pas comparer un score `None` mono-modal au score bimodal.
- **Commandes exécutées** :
  - `PYTHONPATH=backend:. backend/.venv/Scripts/python.exe -m eval.api_consistency --scores eval/results/test/scores_test.csv --dataset-csv eval/subjects.csv --output-dir eval/results/test` ;
  - `PYTHONPATH=. .venv/Scripts/python.exe -m pytest tests/biometrics/test_eval_api_consistency.py -q` depuis `backend` : `15 passed` ;
  - `backend/.venv/Scripts/python.exe -m ruff check eval/api_consistency.py backend/tests/biometrics/test_eval_api_consistency.py` : `All checks passed!`.
- **Résultats réels** (sources : `eval/results/test/api_consistency.json` et
  `api_consistency.md`) :
  - 28 sondes (`/verify` 20, `/identify` 8), 16 réponses 200, 8 erreurs
    d'acquisition comptées (`FACE_DECODE_ERROR: 2`, `FACE_NONE: 1`,
    `FP_DECODE_ERROR: 2`, `FP_LOW_CONTRAST: 1`, `PROBE_MISSING: 2`), 8/8
    messages génériques mappés, 0 décision créée par une requête en échec ;
  - cohérence hors ligne : `16/16` requêtes cohérentes, écart absolu maximal
    sur les scores `0.000000000` (tolérance `1e-5`) ; 4 paires uniques de
    `scores_test.csv` recoupées (sur 6 disponibles), 0 écart, écart maximal
    `0.000000000` ; mono-modalité 8 requêtes (3 visage + 3 empreinte en
    `/verify`, 1 + 1 en `/identify`), 0 écart ;
  - absence de fuite : 28 réponses scannées, 629 littéraux interdits testés,
    0 violation ;
  - latence (sonde mono-modale visage, 502 références actives dont 500
    synthétiques dupliquées, graine `20261219`) : `/verify` 20 mesures,
    médiane `0.610065 s`, p95 `0.645287 s`, max `0.650202 s` (limite `< 3 s` :
    OK) ; `/identify` 5 mesures, médiane `0.693423 s`, p95 `0.711245 s`, max
    `0.711906 s` (limite `< 5 s` : OK) ; profil bimodal informatif :
    `/verify` `4.130004 s`, `/identify` `5.120989 s` (hors cible) ;
  - empreintes reproductibles : `api_consistency.json`
    `8ab415ff672ef4834be2fb64d92f401ce9ee984c2f3b657a05014c2bb1ff9e14`,
    `api_consistency.md`
    `f66d16c5fbb85530c25efd29ff14869b23e0b0ec44912b8265018b1976c938a9`.
- **Limites** : latence mesurée en processus via `TestClient`, hors réseau,
  TLS, proxy et défi cryptographique réel ; les 500 références de latence sont
  synthétiques et dupliquées, sans signification de performance
  d'identification ; la cible de latence est validée sur sonde mono-modale
  visage, le profil bimodal dépassant les cibles sur ce poste à cause de
  l'extraction d'empreinte figée ; cohérence limitée aux 4 échantillons TEST
  valides (2 sujets), sans valeur statistique ; base et clés éphémères, base
  de production non sollicitée.
- **Commit** : `test(eval): add API-versus-offline consistency and latency checks (T21)`.
- **État** : validé.

## T21.6 — Analyse de biais par sous-groupes

- **Objectif** : mesurer FAR/FRR/EER par sous-groupe uniquement lorsque des
  métadonnées réelles existent, avec la taille d'échantillon correspondante, et
  déclarer explicitement toute donnée manquante sans rien inventer.
- **État initial** : le manifeste `eval/subjects.csv` ne contenait que
  `subject_id, split, face_paths, finger_paths` ; aucun attribut démographique
  ni fichier `subject_metadata.csv`, `lfw_attributes.txt` ou métadonnée FVC
  n'était présent localement. Les résultats TEST valides portent sur 4
  échantillons et 2 sujets.
- **Implémentation** :
  - `eval/bias.py` inventorie les colonnes réelles du manifeste, un éventuel
    `eval/subject_metadata.csv` explicite et la présence éventuelle de fichiers
    de métadonnées LFW/FVC optionnels. Aucune dimension n'est déduite d'un nom
    de fichier, d'un chemin, d'un identifiant ou d'un score.
  - Si des dimensions explicites existent, `analyze_subgroups` calcule EER,
    AUC, FAR au `t_high` figé, FRR au `t_high` figé et FRR à la FAR cible DEV
    pour visage, empreinte et fusion, avec le nombre de sujets, d'échantillons
    et de paires par sous-groupe. Une paire imposteur inter-sous-groupes est
    comptée à part et exclue ; une modalité sans paires genuines et imposteurs
    est marquée indisponible (`null`), sans imputation.
  - Sans métadonnées réelles, le rapport JSON/Markdown indique explicitement
    que l'analyse est indisponible et que l'absence de données n'équivaut pas à
    l'absence de biais.
  - Le script refuse toute configuration non conforme au gel T21.1
    (`validate_frozen_configs`) et vérifie la cohérence de la version et du
    `t_high` avec `eval/results/threshold_calibration.json`.
- **Fichiers créés** : `eval/bias.py`,
  `backend/tests/biometrics/test_eval_bias.py`,
  `eval/results/test/bias.json`, `eval/results/test/bias.md`.
- **Fichiers modifiés** : `eval/README.md`, `docs/T21_execution_report.md`.
- **Commandes exécutées** :
  - `PYTHONPATH=backend:. backend/.venv/Scripts/python.exe -m eval.bias --scores eval/results/test/scores_test.csv --manifest eval/subjects.csv --output-dir eval/results/test` ;
  - `PYTHONPATH=. .venv/Scripts/python.exe -m pytest tests/biometrics/test_eval_bias.py -q` depuis `backend` : `7 passed` ;
  - `backend/.venv/Scripts/python.exe -m ruff check eval/bias.py backend/tests/biometrics/test_eval_bias.py` : `All checks passed!`.
- **Résultats réels** (sources : `eval/results/test/bias.json` et `bias.md`) :
  - inventaire : `60` sujets du manifeste (`dev`: `30`, `test`: `30`),
    colonnes `subject_id, split, face_paths, finger_paths`, aucune dimension
    supplémentaire ; `subject_metadata.csv` absent ; métadonnées LFW/FVC
    optionnelles absentes ;
  - TEST : `4` échantillons valides, `2` sujets, `3` paires genuines, `3`
    paires imposteurs ;
  - dimensions détectées : aucune ; dimensions analysées : aucune ; analyse de
    sous-groupes disponible : `false` ;
  - conclusion publiée : aucune analyse démographique n'est réalisable avec les
    métadonnées réelles, et l'absence de données ne permet aucune conclusion
    sur l'absence ou la présence de biais.
  - empreintes : `bias.json`
    `70e6fcf974d19110ac3e1d46226cc2513f1e8456b47e80540b21d58ed8541e88`,
    `bias.md`
    `8a9bcf5af8f937affc55f4d2c654fe6e2ef94436110aed5ccb4865a129a118ca`.
- **Tests** : `backend/tests/biometrics/test_eval_bias.py` couvre le filtrage
  des dimensions explicites, la lecture du manifeste et d'un fichier explicite,
  l'exclusion des paires imposteurs inter-groupes, les modalités
  indisponibles, le rapport sans inférence quand les métadonnées manquent et
  l'analyse quand un fichier explicite est fourni.
- **Limites** : aucune métadonnée démographique réelle n'est disponible dans
  les sources locales ; aucune conclusion d'équité ou d'absence de biais ne peut
  être tirée. Même avec des métadonnées explicites, l'effectif TEST valide
  (4 échantillons, 2 sujets) serait statistiquement insuffisant. Les noms de
  personnes ou de doigts ne sont pas des attributs exploitables de façon
  fiable.
- **Commit** : `feat(eval): add subgroup bias analysis where metadata exists (T21)`.
- **État** : validé (analyse indisponible faute de métadonnées réelles,
  explicitement documentée).

## T21.7 — Scénario d'attaque mono-modalité

- **Objectif** : mesurer expérimentalement, pour chaque réglage de poids, le
  taux d'acceptation par la fusion lorsqu'un attaquant possède une modalité
  authentique de la victime (visage ou empreinte) et présente une autre
  modalité imposteur, en regard des références genuine/genuine et
  imposteur/imposteur. Ne jamais présenter ce résultat comme une résistance au
  spoofing ou une mesure de liveness (absent en V1).
- **État initial** : aucune mesure d'attaque mono-modalité n'existait ; seuls
  les scores TEST gelés, les poids gelés `0,65 / 0,35` et le balayage DEV
  `eval/results/fusion_sweep.csv` (21 réglages de 0 à 1 par pas de 0,05)
  étaient disponibles.
- **Implémentation** :
  - `eval/single_modality_attack.py` valide le gel T21.1, charge les scores
    `scores_test.csv` via `load_test_scores`, applique les bornes min-max
    figées (`face ∈ [-0.12879714531549702, 0.780049906986455]`,
    `fp ∈ [0,0.05]`) et classifie avec les seuils figés sans réétalonnage.
  - Quatre scénarios séparés par réglage de poids : attaque visage authentique
    + empreinte imposteur, attaque visage imposteur + empreinte authentique,
    référence genuine/genuine (deux modalités authentiques) et référence
    imposteur/imposteur. Les essais d'attaque croisent les scores disponibles
    par produit cartésien (hypothèse d'indépendance, aucune nouvelle image).
  - Acceptation = score fusionné `>= t_high` ; acceptation ou revue =
    `>= t_low`. Sorties agrégées : `attack_single_modality.json`, `.csv`,
    `.md`, figure `figures/attack_single_modality.png`. Aucun identifiant, score
    brut par paire ou chemin n'est écrit.
- **Fichiers créés** : `eval/single_modality_attack.py`,
  `backend/tests/biometrics/test_eval_single_modality_attack.py`,
  `eval/results/test/attack_single_modality.json`,
  `eval/results/test/attack_single_modality.csv`,
  `eval/results/test/attack_single_modality.md`,
  `eval/results/test/figures/attack_single_modality.png`.
- **Fichiers modifiés** : `eval/README.md`, `docs/T21_execution_report.md`.
- **Commandes exécutées** :
  - `PYTHONPATH=backend:. backend/.venv/Scripts/python.exe -m eval.single_modality_attack --scores eval/results/test/scores_test.csv --output-dir eval/results/test --figures-dir eval/results/test/figures` ;
  - `PYTHONPATH=. .venv/Scripts/python.exe -m pytest tests/biometrics/test_eval_single_modality_attack.py -q` depuis `backend` : `4 passed` ;
  - `backend/.venv/Scripts/python.exe -m ruff check eval/single_modality_attack.py backend/tests/biometrics/test_eval_single_modality_attack.py` : `All checks passed!`.
- **Résultats réels** (sources : `eval/results/test/attack_single_modality.json`, `.csv`, `.md`) :
  - effectif : `4` échantillons TEST valides, `2` sujets, `3` paires
    genuines, `3` paires imposteurs ; `9` essais d'attaque par scénario
    (`3 × 3`) ;
  - au réglage gelé (`w_face=0,65`, `w_fingerprint=0,35`) : attaque visage
    authentique + empreinte imposteur `0/9` acceptée (`0.000000`, y compris
    sans revue) ; attaque visage imposteur + empreinte authentique `0/9`
    acceptée (`0.000000`) ; référence genuine/genuine `2/3` (`0.666667`) ;
    référence imposteur/imposteur `0/3` (`0.000000`) ;
  - balayage illustratif des poids (seuils gelés inchangés) : l'attaque visage
    authentique n'est acceptée que pour des poids visage élevés (`0,70–0,75` :
    `3/9 = 0.333333` ; `0,80–0,85` : `6/9 = 0.666667` ; `>= 0,90` : `9/9 =
    1.000000`) ; l'attaque empreinte authentique n'est acceptée que pour de
    faibles poids visage (`<= 0,45` : `6/9 = 0.666667` ; `0,50` : `2/9 =
    0.222222` ; `>= 0,55` : `0`) ; la référence genuine est acceptée `2/3`
    jusqu'à `w_face = 0,85` puis `3/3` à partir de `0,90` ; la référence
    imposteur reste à `0/3` pour tous les poids ;
  - empreintes : `attack_single_modality.json`
    `a8ac1bf336da05ce2dcddb0ab5cc2161129c6000213f8f981c5cb7a727e57eb7`,
    `.csv`
    `027ba41c6908701cd09115aef0db6011b963a7c7da727a2f30f8a0aa5402c3a9c`,
    `.md`
    `31cbfbce2312727f58197392ed3d0f34af61d03b07c2fb3586701c2259d30e26`,
    figure
    `6046d232a053e635e49fc6d65575bc6a27b0624c769e6224d8869bc26b467ad4`.
- **Tests** : `backend/tests/biometrics/test_eval_single_modality_attack.py`
  couvre les 21 réglages de poids, les bornes inclusives des zones, la
  séparation attaques/références et l'absence d'identifiants dans les sorties
  agrégées.
- **Limites** : simulation au niveau des scores par produit cartésien
  (indépendance supposée, pas d'acquisition d'image d'attaque) ; aucune mesure
  de spoofing physique ni de liveness (absent V1) ; effectif TEST très faible
  (4 échantillons, 2 sujets) sans valeur statistique ; les seuils sont ceux du
  gel pour tous les poids, le balayage est illustratif et seul `0,65 / 0,35`
  fait foi ; `t_low` et `t_high` sont distants d'une ULP, la zone REVIEW est
  donc quasi inexistante.
- **Commit** : `feat(eval): add single-modality attacker scenario measurement (T21)`.
- **État** : validé.

## T21.8 — Résumé consolidé et rapport final `docs/evaluation.md`

- **Objectif** : produire `eval/results/summary.json` comme source unique de
  vérité et rédiger `docs/evaluation.md` en dix sections imposées, avec chaque
  chiffre issu du résumé et toutes les limites obligatoires.
- **État initial** : `docs/evaluation.md` était le protocole T18, sans
  résultats TEST consolidés ni `eval/results/test/summary.json`.
- **Implémentation** :
  - `eval/build_summary.py` vérifie le gel T21.1, agrège les artefacts TEST
    (`metrics_test.json`, `comparison.csv`/`.md`, `identification_test.json`,
    `exclusions_test.json`, `robustness.json`, `bias.json`,
    `attack_single_modality.json`, `api_consistency.json`, `run_summary.json`,
    `threshold_calibration.json` et figures) dans
    `eval/results/test/summary.json` (clé `artifacts_sha256`, sources,
    paramètres figés, limites).
  - Le rapport `docs/evaluation.md` est rendu depuis le JSON relu sur disque :
    sections 1 protocole et jeux de données, 2 limites des données,
    3 résultats FAR/FRR/EER/CMC, 4 fusion versus modalités, 5 robustesse,
    6 biais, 7 attaque mono-modalité, 8 discussion des seuils avec validation
    API/latence, 9 conclusions prudentes, 10 perspectives V2.
  - Limites obligatoires intégrées : sujets chimériques et surestimation
    possible du gain, SOCOFing absent et altérations synthétiques, faible
    effectif (`4` échantillons, `2` sujets, `116` exclus sur `120` tentés),
    acquisition éloignée catastrophique, absence de liveness en V1, limites des
    mesures API synthétiques, zone REVIEW quasi inexistante à une ULP, absence
    de métadonnées de biais sans conclusion d'équité, identification 1:N
    indisponible, intervalles de confiance non rapportés, seuils calibrés DEV
    uniquement.
- **Fichiers créés** : `eval/build_summary.py`,
  `backend/tests/biometrics/test_eval_summary.py`,
  `eval/results/test/summary.json`, `docs/evaluation.md` (remplacé).
- **Fichiers modifiés** : `eval/README.md`, `docs/T21_execution_report.md`.
- **Commandes exécutées** :
  - `PYTHONPATH=backend:. backend/.venv/Scripts/python.exe -m eval.build_summary --test-dir eval/results/test --summary eval/results/test/summary.json --evaluation docs/evaluation.md` ;
  - `PYTHONPATH=. .venv/Scripts/python.exe -m pytest tests/biometrics/test_eval_summary.py -q` depuis `backend` : `6 passed` ;
  - `backend/.venv/Scripts/python.exe -m ruff check eval/build_summary.py backend/tests/biometrics/test_eval_summary.py` : `All checks passed!`.
- **Résultats agrégés clés** (sources : `eval/results/test/summary.json`) :
  - TEST valide `4` échantillons, `2` sujets, `3` paires genuines, `3` paires
    imposteurs ; EER visage `0.000000`, empreinte `0.250000`, fusion
    `0.000000` ; AUC `1.000000` / `0.833333` / `1.000000` ; bootstrap
    `494/1000` tirages valides, aucun intervalle rapporté ; identification 1:N
    indisponible ;
  - robustesse : `22` conditions (`21` dégradations), `10` sans EER estimable,
    SOCOFing absent ;
  - biais : aucune dimension détectée/analysée, conclusion explicite d'absence
    de conclusion ;
  - attaque mono-modalité au réglage gelé : `0/9` acceptée dans les deux sens,
    `2/3` pour la référence genuine, `0/3` pour la référence imposteur ;
  - API : `16/16` réponses cohérentes, `0` fuite, latences sous cibles sur
    sonde mono-modale visage, profil bimodal informatif hors cible ;
  - empreintes : `summary.json`
    `c484b1553fdbb7ea31b9232929d493ba0a041c1d9ac0a6cfde55ef0d8448df9c`,
    `docs/evaluation.md`
    `af1cfefd1678d34a3d21ecbeb81943dafb10d729a8ed321379d89da2ec47c7f9`.
- **Tests** : `test_eval_summary.py` vérifie la lecture des métadonnées
  bootstrap, le schéma du résumé, les limites obligatoires, la correspondance
  exacte avec les artefacts sources et leurs SHA-256, l'égalité stricte du
  rendu de `docs/evaluation.md` avec le résumé, et l'absence d'identifiants ou
  chemins d'images.
- **Limites** : le rapport ne fait que refléter les limites du jeu TEST réel
  (effectif minuscule, sujets chimériques, pas de liveness, pas de métadonnées
  démographiques, latence API en processus) ; aucune conclusion de production
  ni de conformité n'est tirée.
- **Commit** : `docs(evaluation): add final evaluation report with results and limitations (T21)`.
- **État** : validé.

## T21.9 — Revue finale, contrôles CI et PR

- **Objectif** : relire l'ensemble du lot T21, exécuter les contrôles CI réels, vérifier l'absence de données sensibles dans les sorties versionnées et ouvrir la PR vers `main` sans fusion automatique, avec relecture M2.
- **Revue du lot** :
  - les étapes TEST sont exécutées uniquement avec les configurations gelées T21.1 (`validate_frozen_configs`) ; aucun script de réglage n'est appelé sur TEST ;
  - les sorties `eval/results/test/` sont agrégées (métriques, compteurs, JSON/Markdown/figures) et ne contiennent ni image, ni gabarit, ni embedding, ni identité, ni chemin d'image, ni score brut ;
  - `scores_test.csv` reste ignoré par Git et les fichiers ignorés locaux (`.env`, `eval/subjects.csv`, cache, `scores_test.csv`) ne sont pas suivis ;
  - aucune modification de `main`, aucun force push et aucune réécriture de tag ; les tags `eval-freeze` et `eval-freeze-dev-calibrated-2026-12-18` restent intacts.
- **Contrôles CI réels exécutés** (depuis la racine sauf mention) :
  - `backend/.venv/Scripts/ruff.exe check backend/app` : `All checks passed!` ;
  - vérification Ruff ciblée des nouveaux scripts/tests (`eval/*.py` concernés et `backend/tests/biometrics/test_eval_*.py`) : `All checks passed!` (les scripts historiques `eval/spikes/` ne font pas partie du périmètre CI) ;
  - `backend/.venv/Scripts/bandit.exe -r backend/app -ll` : aucun problème moyen ou haut (`No issues identified` dans la sortie filtrée `-ll`) ;
  - depuis `backend`, `PYTHONPATH=. .venv/Scripts/python.exe -m pytest -q` : `506 passed, 5 skipped, 3 warnings` (les 5 skips sont les tests de modèle visage conditionnés par `FACE_MODEL_TESTS=1`).
- **Nettoyage et contrôle des artefacts** : arbre de travail propre avant le commit ; `git diff --check origin/main...HEAD` sans erreur ; aucun fichier de score brut, image d'entrée, manifeste réel ou gabarit dans les fichiers suivis ajoutés par la branche ; les sorties TEST versionnées sont uniquement les agrégats et figures attendus.
- **PR** : PR #49 ouverte depuis `feat/T21-final-evaluation` vers `main` (<https://github.com/HajarBenbounjima04/biometrie-victimes/pull/49>) ; relecture demandée à M2 (Visage & API / validation d'entrées) dans la description ; aucune fusion automatique effectuée.
- **Commit** : `chore(eval): final cleanup of results and figures (T21)`.
- **État** : contrôles verts, PR ouverte en attente de revue.

## T21.10 — Préparation orale et synthèse finale

- **Objectif** : produire une préparation orale de 16 réponses sourcées sur le
  code et les résultats réels, puis clôturer la documentation continue T21.
- **Fichier créé** : `docs/T21_oral_preparation.md` (SHA-256
  `1e91c53fbf19c3389fd70aa31940428123dc9850320480e07ebb40f869a0d6d2`).
- **Contenu des 16 réponses** :
  1. pipeline visage (InsightFace `buffalo_l`, ArcFace 512-d, cosinus, qualité) ;
  2. empreinte (contrôle qualité, SIFT + RANSAC retenu, minuties prototype
     écarté, coût d'extraction) ;
  3. normalisation min-max bornée et fusion pondérée, mono-modalité sans poids ;
  4. choix des poids `0,65/0,35` sur `dev` uniquement (`78` paires) ;
  5. refus structurel de tout réglage sur TEST après gel SHA-256 ;
  6. seuils gelés, cibles effectives issues des résolutions empiriques, zone
     REVIEW limitée à une ULP et `delta` provisoire ;
  7. résultats 1:1 TEST (`4` échantillons, `2` sujets, `3/3` paires, EER, AUC,
     FAR/FRR), absence d'intervalles de confiance ;
  8. absence de gain de fusion démontré sur TEST et prudence sur les sujets
     chimériques ;
  9. identification 1:N indisponible faute d'effectif ;
  10. robustesse (`22` conditions, `10` sans EER, SOCOFing absent, dégradations
      synthétiques) ;
  11. biais/équité (aucune métadonnée réelle, absence de données ≠ absence de
      biais) ;
  12. scénario d'attaque mono-modalité au niveau des scores (`0/9` pour les deux
      attaques au gel, références `2/3` et `0/3`, aucune mesure de liveness) ;
  13. validation API (`28` sondes, `16/16` cohérence, `0` fuite, latences
      mono-modales sous cibles, profil bimodal informatif hors cible, limites
      `TestClient` et références synthétiques) ;
  14. protections (RBAC, défi ECDSA, chiffrement AES-256-GCM par DEK, HMAC des
      décisions, limites V1) ;
  15. limites principales et conclusions interdites ;
  16. perspectives V2 prioritaires (données, calibration, 1:N, liveness,
      robustesse, optimisation empreinte/réseau réel, industrialisation).
- **Vérification** : les chiffres cités sont issus de
  `eval/results/test/summary.json` ; le document ne contient ni identité, ni
  image, ni gabarit, ni chemin de données.
- **Commandes exécutées** : `sha256sum docs/T21_oral_preparation.md` ;
  `PYTHONPATH=. .venv/Scripts/python.exe -m pytest tests/biometrics/test_eval_summary.py -q`
  depuis `backend` : `6 passed` ; `git diff --check`.
- **Commit** : `docs(eval): add T21 oral preparation guide and final report synthesis (T21)`.
- **État final** : T21.1 à T21.10 documentés, tests/contrôles CI verts, PR #49
  ouverte vers `main` avec relecture M2 demandée et **sans fusion automatique**.

## Correction CI — incohérence SHA-256 T21

- **Symptôme** : sur GitHub Actions (Linux), `tests/biometrics/test_eval_summary.py::test_summary_matches_source_artifacts` échouait sur `attack_single_modality.csv` : empreinte enregistrée `027ba41c6908701cd09115aef0db6011b963a7c7da727a2f30f8a0a5402c3a9c`, empreinte calculée `943984af75f262ea4f953ce35804e6a33b42fdc644f38fa019538187ca902f12`.
- **Cause exacte identifiée** :
  - `attack_single_modality.csv` est généré par `eval/single_modality_attack.py` (T21.7) après le calcul des scores gelés ; les scripts `eval/compare_modalities.py` (T21.3) et `eval/robustness.py` (T21.4) écrivaient aussi leurs CSV avec `csv.DictWriter` sans `lineterminator`, donc avec le défaut Python CRLF, indépendamment de l'OS.
  - `eval/build_summary.py` (T21.8) est exécuté après la génération de tous les artefacts et calcule les SHA-256 sur les octets bruts du disque. Sur le poste Windows, les CSV contenaient donc des CRLF et `summary.json` enregistrait leurs empreintes CRLF.
  - Le dépôt n'avait pas de `.gitattributes` et Git normalisait les CSV en LF dans l'objet versionné ; au checkout Linux de la CI, les fichiers sont en LF. Le test, qui hache les octets réellement présents, calculait donc l'empreinte LF et ne correspondait plus à l'empreinte CRLF enregistrée. Le même défaut latent concernait `comparison.csv` et `robustness.csv` (le test s'arrêtait sur le premier).
  - L'ordre d'exécution n'était pas en cause : les artefacts étaient bien générés avant `summary.json`. Le défaut était l'absence de canonicalisation des fins de ligne entre génération, index Git et checkout CI.
- **Correction appliquée** :
  - `eval/compare_modalities.py`, `eval/robustness.py` et `eval/single_modality_attack.py` écrivent désormais explicitement leurs CSV avec un `lineterminator` LF (et `StringIO(newline="")` pour l'attaque).
  - `.gitattributes` impose `text eol=lf` aux sorties texte `eval/results/**/*.{csv,json,md,txt}` afin que les checkouts Windows et Linux conservent les mêmes octets et les mêmes SHA-256.
  - Les trois CSV ont été régénérés selon le protocole TEST gelé uniquement (aucun réentraînement, réglage, calibration ni modification des scores) : `compare_modalities`, `single_modality_attack` et `robustness` avec les configurations et seuils figés. Tous les autres artefacts (JSON, Markdown, figures) sont restés identiques octet pour octet.
  - `eval/build_summary.py` a été relancé pour recalculer les empreintes réelles ; seules les trois entrées CSV de `artifacts_sha256` et l'empreinte propre de `summary.json` changent, les champs scientifiques de `summary.json` et `docs/evaluation.md` sont inchangés.
- **Tests de non-régression ajoutés** : `test_eval_comparison.py`, `test_eval_degradations.py` et `test_eval_single_modality_attack.py` vérifient que les CSV générés ne contiennent aucun CRLF et se terminent par un saut de ligne LF.
- **Empreintes canoniques après correction** :
  - `attack_single_modality.csv` : `943984af75f262ea4f953ce35804e6a33b42fdc644f38fa019538187ca902f12` ;
  - `comparison.csv` : `b2cf04d409fd9bcc7b1f082214113b6ac95efcfa537a6f4edc4cf2518814e2f5` ;
  - `robustness.csv` : `3daaa479be1bd9e6106de9e82f753381f9121e3d24ae019ed381e7597435ca64` ;
  - `summary.json` : `bdfa25fcf32bf6cb3c5aafddd7d90428f73d3de10560ad3dd6b3761db80ac356` ;
  - `docs/evaluation.md` reste `af1cfefd1678d34a3d21ecbeb81943dafb10d729a8ed321379d89da2ec47c7f9`.
  - Les empreintes CRLF des sections historiques T21.3/T21.4/T21.7/T21.8 sont supersédées par ces valeurs canoniques LF.
- **Paramètres et résultats de calibration** : `backend/config/fusion.json` (`5db7075ac6189c198943b446b40d641523f1b37ffcc9fe1f8081da6b5470de65`), `backend/config/thresholds.json` (`2635b2491f1b601a716920671c27d8a313866c25159284a1b6556969c1f718f8`) et `eval/results/threshold_calibration.json` (`2165bbec0a0a68f1e13308ae96cdbb74347bf82428b8cd097a165753b08cb36b`) sont inchangés ; `scores_test.csv` est inchangé (`18319b73b017a6227c938224395171cc9fbc30eb07bfb44cba84035f6c70fe23`) et aucune calibration n'a été relancée.
- **Commit** : `fix(eval): canonicalize CSV line endings for stable SHA-256 checks (T21)`.
- **État** : correction validée, CI attendue verte.

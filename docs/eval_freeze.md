# Gel des paramètres avant l'évaluation TEST (T21.1)

## Décision de gel

Le gel porte sur les paramètres calibrés exclusivement sur le split `dev` et
fusionnés dans `main` par la Pull Request #48. Le commit de `main` contenant les
paramètres validés est :

- commit : `ae677a304b264ec8f6dd242008a9d79a40aadbfe` (`Merge pull request #48 ...`) ;
- nouveau tag : `eval-freeze-dev-calibrated-2026-12-18` (tag annoté, créé sur ce
  commit et poussé sur `origin`).

L'ancien tag `eval-freeze` reste strictement inchangé et pointe toujours vers
`c593cc3defaa674709202a2671e9b5c477710c53`. Il correspond à une configuration
provisoire antérieure et n'est ni déplacé, ni supprimé, ni réutilisé.

## Paramètres figés

| Fichier | Version | SHA-256 | Statut |
| --- | --- | --- | --- |
| `backend/config/fusion.json` | `dev-tuned-2026-12-18` | `5db7075ac6189c198943b446b40d641523f1b37ffcc9fe1f8081da6b5470de65` | `provisional: false` |
| `backend/config/thresholds.json` | `dev-calibrated-2026-12-18` | `2635b2491f1b601a716920671c27d8a313866c25159284a1b6556969c1f718f8` | `provisional: false` |

Valeurs figées :

- poids de fusion : visage `0.65`, empreinte `0.35` ;
- bornes min-max visage : `[-0.12879714531549702, 0.780049906986455]` ;
- bornes min-max empreinte : `[0.0, 0.05]` ;
- seuils : `t_low = 0.43517487228837165`, `t_high = 0.4351748722883717`,
  `delta = 0.05`, `single_modality_bump = 0.1`.

## Calibration et limites

Les paramètres ont été calculés uniquement sur `dev` (78 paires : 11 genuines,
67 imposteurs, issues de 13 échantillons valides sur 120 ; 107 échantillons
exclus pour erreurs d'acquisition). Les cibles effectives ont été portées aux
résolutions empiriques (`1/67 ≈ 1,49 %` pour la FAR, `1/11 ≈ 9,09 %` pour la
FRR). Les métadonnées détaillées sont dans
`eval/results/threshold_calibration.json`.

`delta = 0.05` reste provisoire (`delta_provisional: true`) car aucune marge
d'identification calibrée n'est disponible ; `single_modality_bump` n'a pas été
modifié. Les paramètres ne sont pas prêts pour la production et restent
exploratoires. À partir de ce gel, aucune modification des poids, seuils,
bornes, normalisations ou de `single_modality_bump` n'est autorisée. Toute
anomalie constatée sur TEST sera documentée sans réajustement.

## Reproductibilité et refus de TEST

- `eval.tune_fusion` et `eval.calibrate_thresholds` refusent tout split autre
  que `dev` ; ils refusent donc explicitement `test`.
- Les sorties DEV (`threshold_calibration.json`, configurations) se
  reproduisent à l'octet près avec la graine `42` ; les empreintes SHA-256
  ci-dessus ont été vérifiées avant et après le gel.
- `eval.results/test/scores_test.csv` est ignoré par Git et ne doit jamais être
  versionné ; seuls les agrégats non identifiants pourront l'être.

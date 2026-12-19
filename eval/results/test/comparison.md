# Comparaison visage, empreinte et fusion — split TEST gelé

Généré à partir de `eval/results/test/scores_test.csv` avec les paramètres figés T21.1. Aucune donnée brute d'identité n'est incluse.

## Effectif et seuils

- Échantillons valides : `4`
- Paires genuines : `3`
- Paires imposteurs : `3`
- `t_high` figé : `0.4351748722883717`
- FAR cible effective (calibration DEV) : `0.014925373134328358`

## Métriques de vérification

| Modalité | EER | AUC | FAR à t_high | FRR à t_high | FRR à FAR cible |
| --- | ---: | ---: | ---: | ---: | ---: |
| Visage | 0.000000 | 1.000000 | 0.000000 | 0.666667 | 0.000000 |
| Empreinte | 0.250000 | 0.833333 | 0.000000 | 1.000000 | 0.328358 |
| Fusion | 0.000000 | 1.000000 | 0.000000 | 0.333333 | 0.000000 |

## Intervalles de confiance par bootstrap sujet

Bootstrap non paramétrique par sujet : `1000` tirages, graine `42`. Rééchantillonnage des `2` sujets avec remise ; les paires partageant un sujet sont conservées comme dépendantes. Tirages valides : `494` ; tirages indéfinis (absence de paires genuines ou imposteurs) : `506`.

**Intervalles de confiance non rapportés (N/A)** : Un seul sujet fournit toutes les paires genuines : la variabilité inter-sujets des paires genuines n'est pas estimable.

Les échantillons bootstrap valides sont insuffisants ou dégénérés pour estimer une variabilité inter-sujets fiable ; aucune précision statistique n'est revendiquée. Les colonnes d'intervalle de `comparison.csv` restent vides.

## Gain de fusion (réduction relative de l'EER)

- Meilleure modalité seule : `Visage` (EER = `0.000000`).
- EER fusion : `0.000000` ; différence absolue vs meilleure modalité seule : `0.000000`.
- Réduction relative vs visage : indéterminée (EER visage nulle).
- Réduction relative vs empreinte : `1.000000`.
- Réduction relative vs meilleure modalité seule : indéterminée (EER de référence nulle).

**Constat** : sur cet échantillon TEST, la fusion n'améliore pas l'EER par rapport à la meilleure modalité seule. Les causes possibles incluent le très faible effectif, la résolution empirique grossière (une erreur vaut `1/N_genuines` ou `1/N_imposteurs`), le plancher EER déjà atteint par le visage, et des poids et seuils calibrés uniquement sur DEV. Ce résultat ne doit pas être interprété comme une preuve d'absence de gain.

## Limites

- Effectif TEST extrêmement réduit ; les paires sont corrélées au sein des sujets et des échantillons.
- Les chiffres sont descriptifs et ne constituent pas une validation de généralisation.
- Aucun paramètre n'a été réglé ou modifié sur TEST.

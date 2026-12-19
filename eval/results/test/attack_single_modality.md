# Scénario d'attaque mono-modalité — TEST gelé (T21.7)

Mesure expérimentale au niveau des scores, avec les paramètres gelés T21.1
(`fusion.json` version `dev-tuned-2026-12-18`, `thresholds.json` version
`dev-calibrated-2026-12-18`), sans aucun réétalonnage.

## Définitions

- Attaque visage authentique + empreinte imposteur : score visage d'une paire
  genuine croisé avec un score d'empreinte d'une paire imposteur.
- Attaque visage imposteur + empreinte authentique : score visage d'une paire
  imposteur croisé avec un score d'empreinte d'une paire genuine.
- Références : paires TEST genuine/genuine et imposteur/imposteur originales.
- Acceptation : score fusionné `>= t_high` (0.4351748722883717).
  Acceptation ou revue : score `>= t_low` (0.43517487228837165).

## Effectif

- Échantillons TEST valides : `4` ; sujets : `2`.
- Paires genuines : `3` ; paires imposteurs : `3`.
- Essais d'attaque par scénario : `9` (produit cartésien des scores disponibles).

## Poids gelés (`w_face=0.65`, `w_fingerprint=0.35`)

| Scénario | Essais | ACCEPT | REVIEW | REJECT | Taux d'acceptation | Taux acceptation+revue |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Attaque : visage authentique + empreinte imposteur | 9 | 0 | 0 | 9 | 0.000000 | 0.000000 |
| Attaque : visage imposteur + empreinte authentique | 9 | 0 | 0 | 9 | 0.000000 | 0.000000 |
| Référence : deux modalités authentiques | 3 | 2 | 0 | 1 | 0.666667 | 0.666667 |
| Référence : deux modalités imposteur | 3 | 0 | 0 | 3 | 0.000000 | 0.000000 |

## Analyse distincte des poids

Seuils gelés conservés sans réétalonnage ; tableau complet dans
`attack_single_modality.csv` et figure `figures/attack_single_modality.png`.

| `w_face` | `w_fingerprint` | Attaque visage authentique | Attaque empreinte authentique | Réf. genuine | Réf. imposteur |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 0.00 | 1.00 | 0.000000 | 0.666667 | 0.666667 | 0.000000 |
| 0.05 | 0.95 | 0.000000 | 0.666667 | 0.666667 | 0.000000 |
| 0.10 | 0.90 | 0.000000 | 0.666667 | 0.666667 | 0.000000 |
| 0.15 | 0.85 | 0.000000 | 0.666667 | 0.666667 | 0.000000 |
| 0.20 | 0.80 | 0.000000 | 0.666667 | 0.666667 | 0.000000 |
| 0.25 | 0.75 | 0.000000 | 0.666667 | 0.666667 | 0.000000 |
| 0.30 | 0.70 | 0.000000 | 0.666667 | 0.666667 | 0.000000 |
| 0.35 | 0.65 | 0.000000 | 0.666667 | 0.666667 | 0.000000 |
| 0.40 | 0.60 | 0.000000 | 0.666667 | 0.666667 | 0.000000 |
| 0.45 | 0.55 | 0.000000 | 0.666667 | 0.666667 | 0.000000 |
| 0.50 | 0.50 | 0.000000 | 0.222222 | 0.666667 | 0.000000 |
| 0.55 | 0.45 | 0.000000 | 0.000000 | 0.666667 | 0.000000 |
| 0.60 | 0.40 | 0.000000 | 0.000000 | 0.666667 | 0.000000 |
| 0.65 | 0.35 | 0.000000 | 0.000000 | 0.666667 | 0.000000 |
| 0.70 | 0.30 | 0.333333 | 0.000000 | 0.666667 | 0.000000 |
| 0.75 | 0.25 | 0.333333 | 0.000000 | 0.666667 | 0.000000 |
| 0.80 | 0.20 | 0.666667 | 0.000000 | 0.666667 | 0.000000 |
| 0.85 | 0.15 | 0.666667 | 0.000000 | 0.666667 | 0.000000 |
| 0.90 | 0.10 | 1.000000 | 0.000000 | 1.000000 | 0.000000 |
| 0.95 | 0.05 | 1.000000 | 0.000000 | 1.000000 | 0.000000 |
| 1.00 | 0.00 | 1.000000 | 0.000000 | 1.000000 | 0.000000 |

## Limites

- Mesure expérimentale au niveau des scores par produit cartésien : hypothèse d'indépendance entre score visage et score empreinte, sans nouvelle acquisition d'images.
- Ne simule pas une attaque de présentation physique ni le spoofing : aucun mécanisme de liveness n'est implémenté en V1.
- Effectif TEST très faible (4 échantillons valides, 2 sujets, 3 paires genuines, 3 paires imposteurs) : taux observés grossiers, sans valeur statistique ni intervalle de confiance.
- Les seuils figés sont conservés pour tous les réglages de poids ; l'analyse des poids est illustrative et ne réétalonne rien. Seul le réglage gelé (0,65 / 0,35) fait foi.
- Les normes min-max sont celles du gel T21.1 (bornes DEV) et aucune modalité n'est absente : le mode fusion est BOTH.

## Sources

- `eval/results/test/attack_single_modality.json`
- `eval/results/test/attack_single_modality.csv`
- `eval/results/test/figures/attack_single_modality.png`

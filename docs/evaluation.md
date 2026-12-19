# Évaluation finale biométrique — rapport (T21)

> **Source unique de vérité :** tous les chiffres de ce document sont générés
> depuis [`eval/results/summary.json`](../eval/results/summary.json), lui-même
> agrégé à partir des artefacts TEST figés listés dans ce JSON. Ce rapport ne
> contient aucune donnée biométrique brute, identité, image, gabarit ni chemin
> d'image.

## 1. Protocole et jeux de données

- **Split évalué :** `test`, exécuté avec les paramètres gelés
  T21.1 (`frozen: true`), graine
  `42`. Aucun réglage, aucune calibration et aucune
  normalisation n'ont été effectués après le gel ; seules les sorties du
  pipeline TEST figé sont agrégées ici.
- **Sources :** visage `LFW (lfw_funneled)` et empreinte
  `FVC 2000/2002/2004 Set B` ; SOCOFing disponible :
  `false`.
- **Manifeste local :** `60` sujets au total,
  répartition `dev=30` et
  `test=30`. Le manifeste réel
  reste local et ignoré par Git.
- **Effectif TEST :** `120`
  échantillons TEST tentés ; `116` exclus par le
  contrôle qualité de base et `4` éligibles.
  L'échantillon valide final comporte `4`
  échantillons, `2` sujets,
  `3` paires genuines et
  `3` paires imposteurs.
- **Exclusions TEST par modalité :** visage
  `{"FACE_BLURRY": 1, "FACE_MULTIPLE": 20, "FACE_NONE": 2, "FACE_TOO_SMALL": 5}` ; empreinte
  `{"FP_LOW_CONTRAST": 114}`.
- **Fusion figée :** poids `visage=0.65` et
  `empreinte=0.35`, bornes min-max
  `visage=[-0.12879714531549702, 0.780049906986455]`,
  `empreinte=[0.0, 0.05]`,
  version `dev-tuned-2026-12-18`, SHA-256 `5db7075ac6189c198943b446b40d641523f1b37ffcc9fe1f8081da6b5470de65`.
- **Seuils figés :** version `dev-calibrated-2026-12-18`, `t_low=0.43517487228837165`,
  `t_high=0.4351748722883717`, `delta=0.05`,
  `single_modality_bump=0.1`, SHA-256
  `2635b2491f1b601a716920671c27d8a313866c25159284a1b6556969c1f718f8`.
- **Reproductibilité :** les empreintes SHA-256 de tous les artefacts agrégés
  sont consignées dans `artifacts_sha256` de `summary.json` et les étapes TEST
  exécutées sont `compute_scores, plots, identification, test_evaluation, comparison, robustness`.

## 2. Limites des données

Ces limites sont obligatoires et s'appliquent à tous les résultats ci-dessous.

- Sujets chimériques : chaque sujet associe un visage LFW et un doigt FVC provenant d'individus différents ; l'indépendance artificielle entre modalités peut surestimer le gain de la fusion par rapport à des acquisitions réelles corrélées.
- Surestimation possible du gain de fusion : même avec cette hypothèse d'indépendance favorable, la différence d'EER entre la fusion et la meilleure modalité seule est de 0.0 sur TEST ; le faible effectif ne permet pas de conclure à un gain.
- SOCOFing et altérations synthétiques : SOCOFing est absent localement (entries_detected=0) ; les dégradations de robustesse sont simulées en mémoire sur des images publiques LFW/FVC non dégradées, pas issues d'acquisitions altérées réelles.
- Faible effectif : 4 échantillons TEST valides (2 sujets, 3 paires genuines, 3 paires imposteurs) sur 120 échantillons TEST tentés (116 exclus) ; chaque erreur vaut 1/N et les chiffres sont descriptifs.
- Acquisition éloignée et catastrophe : les exclusions qualité sont massives (116 échantillons exclus sur 120, dont 114 empreintes à faible contraste) et l'échantillon valide s'effondre à 4 ; les images LFW/FVC de laboratoire ne représentent pas des conditions réelles de catastrophe.
- Absence de liveness : aucun mécanisme de détection de présentation ou de spoofing n'est implémenté en V1 ; le scénario T21.7 est une simulation au niveau des scores, pas une mesure de résistance au spoofing physique.
- Limites des mesures API synthétiques : cohérence API/hors ligne limitée à 4 échantillons TEST valides (2 sujets) ; latence mesurée en processus via TestClient, sans réseau, TLS, proxy ni défi cryptographique réel ; 500 références synthétiques dupliquées explicitement non biométriques (502 références actives, graine 20261219) ; sonde de latence mono-modale visage, profil bimodal informatif 4.130004 s (`/verify`) et 5.120989 s (`/identify`) hors cible sur ce poste.
- Zone REVIEW quasi inexistante : t_low = 0.43517487228837165 et t_high = 0.4351748722883717 sont distants d'une ULP (5.551115123125783e-17, soit 1.000 ULP) ; la zone REVIEW est pratiquement vide.
- Biais : aucune métadonnée démographique réelle n'est disponible ; l'absence de données n'équivaut pas à l'absence de biais et aucune conclusion d'équité n'est possible. Même avec des métadonnées explicites, l'effectif TEST valide (4 échantillons, 2 sujets) serait insuffisant.
- Identification 1:N indisponible sur TEST : effectif insuffisant (chaque sujet doit disposer d'au moins deux échantillons valides et contigus) ; aucun CMC, FNIR ou FPIR TEST n'est produit.
- Intervalles de confiance non rapportés : le bootstrap par sujet retient 494 tirages valides sur 1000 (506 indéfinis) et aucun intervalle n'est estimé ; les métriques restent descriptives.
- Paramètres calibrés sur DEV uniquement (78 paires : 11 genuines, 67 imposteurs), cibles FAR/FRR effectives adaptées aux résolutions empiriques, marge delta provisoire, low_sample_size et production_ready à false ; aucun réglage sur TEST.

## 3. Résultats FAR, FRR, EER et CMC

### Vérification 1:1 sur TEST figé

Seuil de décision gelé : `t_high=0.4351748722883717` ; cible FAR
effective issue de la calibration DEV :
`0.014925373134328358`. Effectif : `4`
échantillons, `3` paires genuines,
`3` paires imposteurs.

| Modalité | EER | AUC | FAR à `t_high` | FRR à `t_high` | FRR à FAR cible |
| --- | ---: | ---: | ---: | ---: | ---: |
| Visage | 0.000000 | 1.000000 | 0.000000 | 0.666667 | 0.000000 |
| Empreinte | 0.250000 | 0.833333 | 0.000000 | 1.000000 | 0.328358 |
| Fusion | 0.000000 | 1.000000 | 0.000000 | 0.333333 | 0.000000 |

Ces valeurs sont purement descriptives : avec `3`
paires genuines et `3` paires imposteurs, une
seule erreur modifie fortement chaque taux.

### Intervalles de confiance

Bootstrap non paramétrique par sujet : `1000` tirages, graine
`42`, `2` sujets
rééchantillonnés. Tirages valides : `494` ;
tirages indéfinis : `506`. Aucun intervalle de
confiance n'est rapporté (`confidence_intervals_reported:
false`) ; les colonnes
d'intervalle de `comparison.csv` restent vides.

### Identification 1:N

Disponibilité : `false`. Motif :
*Effectif insuffisant pour l'identification ouverte : chaque sujet doit disposer d'au moins deux échantillons valides et contigus.* Aucune métrique CMC, FNIR ou FPIR TEST n'est donc
publiée ; le nombre d'échantillons et de sujets est respectivement
`4` et `2`.

Figures : `figures/roc_test.png`, `figures/det_test.png`,
`figures/comparison_roc.png`, `figures/comparison_det.png`,
`figures/far_frr_threshold_test.png`.

## 4. Fusion versus modalités

- Meilleure modalité seule sur TEST : **Visage** avec
  EER `0.000000`.
- EER de la fusion : `0.000000`.
- Différence absolue d'EER fusion vs meilleure modalité seule :
  `0.000000`.
- Réduction relative de l'EER vs visage :
  `N/A` ; vs empreinte :
  `1.000000` ; vs meilleure modalité seule :
  `N/A`.

**Constat tel quel :** sur cet échantillon TEST, la fusion ne réduit pas
l'EER par rapport à la meilleure modalité seule
(différence `0.000000`). Ce
résultat ne démontre pas une absence générale de gain : il reflète aussi le
plancher EER de la modalité visage, la résolution grossière due au très faible
effectif, la calibration DEV des poids et le caractère chimérique des sujets
(qui peut au contraire surestimer un gain).

## 5. Robustesse

- Conditions évaluées : `22` au total, dont
  `21` conditions dégradées et la
  ligne de base.
- Conditions dont l'EER est indisponible (`N/A`) :
  `10` au total, dont
  `10` parmi les
  conditions dégradées ; `12` conditions
  disposent de paires genuines et impostaires suffisantes.
- Dégradations appliquées en mémoire, sans écriture disque et sans modifier les
  images ni les paramètres figés : paramètres complets dans
  `summary.json` (`robustness.degradation_parameters`).
- SOCOFing : disponible `false`,
  évalué `false` ; aucune
  altération SOCOFing n'est mesurée.

| Condition | Échantillons valides | Paires G/I | EER visage | EER empreinte | EER fusion |
| --- | ---: | ---: | ---: | ---: | ---: |
| `baseline` | 4 | 3 / 3 | 0.000000 | 0.250000 | 0.000000 |
| `face_gaussian_blur_sigma_1.5` | 0 | 0 / 0 | N/A | N/A | N/A |
| `face_gaussian_blur_sigma_3` | 0 | 0 / 0 | N/A | N/A | N/A |
| `face_gaussian_blur_sigma_6` | 0 | 0 / 0 | N/A | N/A | N/A |
| `face_gaussian_noise_sigma_15` | 4 | 3 / 3 | 0.000000 | 0.250000 | 0.000000 |
| `face_gaussian_noise_sigma_30` | 3 | 1 / 2 | 0.000000 | 0.000000 | 0.000000 |
| `face_gaussian_noise_sigma_60` | 0 | 0 / 0 | N/A | N/A | N/A |
| `face_partial_occlusion_area_0.10` | 4 | 3 / 3 | 0.000000 | 0.250000 | 0.000000 |
| `face_partial_occlusion_area_0.20` | 0 | 0 / 0 | N/A | N/A | N/A |
| `face_partial_occlusion_area_0.35` | 0 | 0 / 0 | N/A | N/A | N/A |
| `face_jpeg_low_quality_quality_30` | 4 | 3 / 3 | 0.000000 | 0.250000 | 0.000000 |
| `face_jpeg_low_quality_quality_15` | 4 | 3 / 3 | 0.000000 | 0.250000 | 0.000000 |
| `face_jpeg_low_quality_quality_5` | 3 | 1 / 2 | 0.000000 | 0.000000 | 0.000000 |
| `fingerprint_crop_keep_0.85` | 4 | 3 / 3 | 0.000000 | 0.333333 | 0.000000 |
| `fingerprint_crop_keep_0.70` | 4 | 3 / 3 | 0.000000 | 0.333333 | 0.000000 |
| `fingerprint_crop_keep_0.55` | 4 | 3 / 3 | 0.000000 | 0.500000 | 0.000000 |
| `fingerprint_gaussian_noise_sigma_10` | 3 | 1 / 2 | 0.000000 | 0.500000 | 0.000000 |
| `fingerprint_gaussian_noise_sigma_20` | 3 | 1 / 2 | 0.000000 | 0.000000 | 0.000000 |
| `fingerprint_gaussian_noise_sigma_40` | 2 | 0 / 1 | N/A | N/A | N/A |
| `fingerprint_rotation_angle_5` | 2 | 0 / 1 | N/A | N/A | N/A |
| `fingerprint_rotation_angle_15` | 2 | 0 / 1 | N/A | N/A | N/A |
| `fingerprint_rotation_angle_30` | 1 | 0 / 0 | N/A | N/A | N/A |

Figures : `figures/robustness_face.png`,
`figures/robustness_fingerprint.png`, `figures/robustness_fusion.png`. Les
conditions `N/A` ne sont jamais remplacées par une valeur arbitraire ; avec
`4` échantillons de base, ces résultats
sont purement descriptifs.

## 6. Biais par sous-groupes

- Inventaire des métadonnées réelles : colonnes du manifeste
  `subject_id, split, face_paths, finger_paths` ; dimensions
  supplémentaires `aucune` ;
  fichier explicite `subject_metadata.csv`
  présent : `false` ;
  métadonnées LFW optionnelles présentes :
  `false` ;
  métadonnées FVC optionnelles présentes :
  `false`.
- Dimensions détectées : `0` ; dimensions
  analysées : `0`.
- Analyse de sous-groupes disponible :
  `false`. Motif : *Aucune métadonnée démographique ou de sous-groupe réelle n'est disponible dans le manifeste ou un fichier explicite ; les noms de fichiers et chemins ne sont jamais utilisés pour inférer un attribut.*
- Constat : *Aucune analyse de sous-groupes démographiques n'est réalisable avec les métadonnées réelles disponibles. L'absence de données ne permet aucune conclusion sur l'absence ou la présence de biais.* L'absence de données démographiques
  n'équivaut pas à l'absence de biais ; aucune garantie d'équité n'est
  revendiquée. Même avec des métadonnées explicites, l'effectif TEST valide
  (`4` échantillons, `2`
  sujets) serait statistiquement insuffisant.

## 7. Attaque mono-modalité

- Effectif : `4` échantillons TEST valides,
  `2` sujets, `3` paires genuines,
  `3` paires imposteurs ; `9`
  essais par scénario d'attaque (produit cartésien des scores disponibles).
- Au réglage gelé (`w_face=0.65`,
  `w_fingerprint=0.35`) :

| Scénario | Essais | ACCEPT | REVIEW | REJECT | Taux d'acceptation | Taux acceptation + revue |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Attaque : visage authentique + empreinte imposteur | 9 | 0 | 0 | 9 | 0.000000 | 0.000000 |
| Attaque : visage imposteur + empreinte authentique | 9 | 0 | 0 | 9 | 0.000000 | 0.000000 |
| Référence : deux modalités authentiques | 3 | 2 | 0 | 1 | 0.666667 | 0.666667 |
| Référence : deux modalités imposteur | 3 | 0 | 0 | 3 | 0.000000 | 0.000000 |

- Analyse distincte des poids (`21` réglages de
  `0.0` à
  `1.0`, pas de
  `0.05`,
  seuils gelés conservés sans réétalonnage ; voir
  `attack_single_modality.csv` et
  `figures/attack_single_modality.png`) :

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

**Interprétation prudente :** au réglage gelé, les deux scénarios d'attaque
mono-modalité ont un taux d'acceptation de
`0.000000`
(visage authentique) et
`0.000000`
(empreinte authentique), contre
`0.666667`
pour la référence genuine et
`0.000000`
pour la référence imposteur. Il s'agit d'une mesure expérimentale au niveau des
scores, avec hypothèse d'indépendance entre modalités ; elle **ne mesure ni le
spoofing, ni une attaque de présentation physique**, car le liveness n'est pas
implémenté en V1. Les réglages de poids autres que le gel sont illustratifs et
ne font pas foi.

## 8. Discussion des seuils, cohérence API et latence

### Paramètres et calibration

- Seuils gelés : `t_low=0.43517487228837165`, `t_high=0.4351748722883717`,
  `delta=0.05`, `single_modality_bump=0.1`,
  `provisional=false` (SHA-256
  `2635b2491f1b601a716920671c27d8a313866c25159284a1b6556969c1f718f8`).
- Calibration DEV : `78` paires
  (`11` genuines, `67`
  imposteurs). Cibles demandées :
  FAR `0.01` et FRR
  `0.01` ; cibles effectives après résolution :
  FAR `0.014925373134328358` et FRR
  `0.09090909090909091`.
- Indicateurs de prudence : `delta_provisional=true`,
  `low_sample_size=true`,
  `production_ready=false`.
- Zone REVIEW : largeur
  `5.551115123125783e-17` (soit
  `1.000` ULP à `t_high`), donc
  quasi inexistante (`effectively_empty=true`).
  En pratique, un score est accepté à partir de `t_high`, rejeté en dessous de
  `t_low`, et la zone intermédiaire est réduite à une ULP ; le bump
  mono-modal de `0.1` augmente le seuil haut
  lorsque `mode != BOTH`.

### Validation API, absence de fuite et cohérence hors ligne (T21.5)

- Sondes exécutées : `28` au total (`/verify` :
  `20`, `/identify` : `8`), dont
  `16` réponses `200` et
  `8` erreurs d'acquisition
  (`{"FACE_DECODE_ERROR": 2, "FACE_NONE": 1, "FP_DECODE_ERROR": 2, "FP_LOW_CONTRAST": 1, "PROBE_MISSING": 2}`).
- Réponses en échec ayant créé une décision :
  `true` ; messages
  génériques mappés : `0` écart(s).
- Cohérence API/hors ligne : `16/16`
  requêtes cohérentes, écart absolu maximal sur les scores
  `0.0` (tolérance `1e-05`) ;
  recoupement de `scores_test.csv` : `4`
  paires uniques sur `6` disponibles,
  `0` écart, écart maximal
  `0.0` ; mono-modalité :
  `8` requêtes vérifiées,
  `0` écart.
- Absence de fuite : `28` réponses scannées,
  `629` littéraux interdits testés,
  `0` violation(s) ; clés, chemins, gabarits et
  jetons longs contrôlés.
- Latence (`TestClient` ASGI en processus, serveur préchauffé, `ENV=test` avec
  `challenge_stub` ; hors réseau, TLS et défi crypto réel) :
  - `/verify` 1:1, `20` mesures : médiane
    `0.610065` s, p95 `0.645287` s,
    max `0.650202` s, limite `< 3.0` s
    (`passed=true`) ;
  - `/identify` 1:N, `5` mesures contre
    `502` références actives dont
    `500` synthétiques dupliquées non
    biométriques (graine `20261219`) : médiane
    `0.693423` s, p95 `0.711245` s,
    max `0.711906` s, limite `< 5.0` s
    (`passed=true`) ;
  - sonde de latence mono-modale visage (`face_only`) ;
    profil bimodal informatif hors cible : `/verify`
    `4.130004` s et `/identify`
    `5.120989` s.
- Les contrôles T21.5 sont tous validés (`all_checks_passed:
  true`) ; la portée et les limites de
  ces mesures synthétiques sont détaillées en section 2.

## 9. Conclusions prudentes

- **Prototype académique uniquement :** aucune aptitude au déploiement
  opérationnel, aucune conformité réglementaire et aucune donnée de victime
  réelle ne sont revendiquées.
- **Vérification 1:1 :** sur `4` échantillons TEST
  valides (`3` paires genuines,
  `3` paires imposteurs), l'EER est de
  `0.000000` pour le visage,
  `0.250000` pour l'empreinte et
  `0.000000` pour la fusion ; ces
  chiffres sont descriptifs et sans intervalle de confiance.
- **Fusion :** aucun gain d'EER n'est démontré face à la meilleure modalité
  seule (différence
  `0.000000`), et les sujets
  chimériques pourraient au contraire surestimer un gain futur.
- **Identification 1:N :** indisponible sur TEST
  (`available=false`) ; aucun CMC/FNIR/FPIR
  n'est affirmé.
- **Robustesse :** `10` conditions
  sur `22` n'ont pas d'EER estimable ; les
  résultats restants sont descriptifs et les dégradations sont synthétiques.
- **Biais :** aucune analyse de sous-groupes n'est possible faute de
  métadonnées réelles ; l'absence de données ne prouve pas l'absence de biais.
- **Attaque mono-modalité :** au réglage gelé, les attaques simulées ne sont
  acceptées dans aucun essai
  (`0/9`
  et
  `0/9`),
  mais cela ne préjuge ni du spoofing physique ni du liveness, inexistants en
  V1.
- **API et latence :** cohérence API/hors ligne
  `16/16`, aucune
  fuite détectée, latences 1:1 et 1:N sous les cibles sur sonde mono-modale
  visage, mais profil bimodal informatif au-delà des cibles sur ce poste.
- **Seuils :** calibrés sur DEV uniquement, cibles effectives grossières, marge
  `delta` provisoire et zone REVIEW quasi inexistante ; ils ne sont pas prêts
  pour la production.

## 10. Perspectives V2

- **Données plus représentatives et plus nombreuses :** augmenter l'effectif
  TEST, éviter les sujets chimériques ou quantifier l'écart avec des
  acquisitions réelles corrélées, et collecter des conditions dégradées
  réalistes (acquisition éloignée, catastrophe) avec validation éthique et
  juridique.
- **Identification 1:N :** constituer un jeu TEST permettant CMC, FNIR et FPIR
  avec un nombre d'échantillons par sujet suffisant.
- **Liveness et sécurité :** implémenter et évaluer des mécanismes
  anti-spoofing / détection de présentation avant toute interprétation du
  scénario mono-modalité comme résistance à une attaque physique.
- **Biais et équité :** collecter des métadonnées explicites et consenties,
  puis analyser FAR/FRR/EER par sous-groupe avec des effectifs adaptés ;
  l'absence de métadonnées actuelles n'est pas une preuve d'équité.
- **Calibration et seuils :** disposer d'assez de paires DEV/TEST pour réduire
  les résolutions empiriques, calibrer la marge `delta`, viser une zone REVIEW
  réellement utile (les seuils `t_low`/`t_high` actuels sont distants d'une ULP)
  et confirmer ou infirmer un gain de fusion avec intervalles de confiance.
- **Robustesse et SOCOFing :** intégrer des altérations réelles ou validées et
  SOCOFing si son usage est autorisé, en conservant des paires non synthétiques
  et des effectifs suffisants.
- **Ingénierie et performance :** optimiser l'extraction d'empreinte pour le
  profil bimodal (au-delà des cibles de latence sur ce poste), tester la
  latence hors `TestClient` (réseau, TLS, défi cryptographique réel) et viser
  une charge 1:N avec références réelles plutôt que synthétiques dupliquées.
- **Reproductibilité :** conserver `summary.json` comme source unique de
  vérité, vérifier ses empreintes et refuser toute modification des paramètres
  gelés dans l'évaluation finale.

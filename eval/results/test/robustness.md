# Robustesse sous dégradations d'image — TEST gelé

Dégradations appliquées en mémoire aux images des échantillons TEST valides, sans modifier les images originales ni les paramètres figés.

## Effectif et méthode

- Échantillons TEST de base valides : `4` (sur `4` échantillons TEST éligibles aux scores ; les autres échantillons TEST sont déjà exclus par le contrôle qualité de base).
- Paires de référence : `3` genuines, `3` imposteurs.
- Graine fixe : `42`.
- Les images dégradées ne sont jamais écrites sur disque.

## Paramètres des dégradations

- Visage : flou gaussien sigma `1.5`, `3.0`, `6.0` ; bruit gaussien sigma `15`, `30`, `60` (niveaux 0–255) ; occultation carrée centrée d'aire `10 %`, `20 %`, `35 %` ; JPEG qualité `30`, `15`, `5`.
- Empreinte : recadrage centré conservant `85 %`, `70 %`, `55 %` de chaque dimension ; bruit gaussien sigma `10`, `20`, `40` ; rotation `5`, `15`, `30` degrés.
- SOCOFing : absent localement ; aucune altération SOCOFing mesurée.

## Résultats EER

| Condition | Échantillons valides | Paires genuines / imposteurs | EER visage | EER empreinte | EER fusion |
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

## Interprétation et limites

- Les EER `N/A` correspondent à des conditions sans paire genuines ou sans paire imposteur après exclusions d'acquisition ; elles ne sont pas remplacées par une valeur arbitraire.
- Avec un effectif de base de 4 échantillons et 6 paires, ces chiffres sont purement descriptifs et ne permettent pas de conclure à une robustesse générale.
- Les niveaux de dégradation sont fixés avant l'exécution ; aucun réglage n'a été effectué sur TEST.
- Les résultats détaillés et les compteurs d'erreurs d'acquisition sont dans `robustness.json` et `robustness.csv`.

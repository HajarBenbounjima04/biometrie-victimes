# Fingerprint spike (T03)

## Objectif et périmètre

Ce spike évalue la faisabilité de l'amélioration et de l'extraction de minuties, puis compare un prototype d'appariement par minuties au repli SIFT + RANSAC. Les essais réalisés jusqu'ici utilisent des images synthétiques : ils valident l'exécution des outils, mais ne constituent pas une évaluation biométrique sur SOCOFing.

## Environnement

- Python 3.14.4 dans l'environnement virtuel du spike.
- `fingerprint-enhancer` 0.0.14 et `fingerprint-feature-extractor` 0.0.10.
- OpenCV 5.1.0; les fonctions `cv2.SIFT_create`, `cv2.estimateAffinePartial2D` et la constante `cv2.RANSAC` sont disponibles.
- Les versions directes sont fixées dans `backend/spikes/fingerprint/requirements-spike.txt`.
- Les images utilisées et les fichiers générés sous `backend/spikes/fingerprint/out/` restent locaux et sont ignorés par Git.

## Démarche et observations

1. `01_inspect_apis.py` a inspecté les API installées. L'amélioration utilise `enhance_fingerprint`; l'extraction utilise `extract_minutiae_features`, qui retourne les listes des terminaisons et des bifurcations. Les angles `Orientation` sont en degrés et peuvent être négatifs. Les détails vérifiés sont consignés dans `backend/spikes/fingerprint/NOTES.md`.
2. `02_load_samples.py` charge dix images grayscale depuis `DATA_DIR` et affiche leur forme, leur type et leur plage de valeurs. Le test réalisé avec dix images synthétiques passe; les dimensions des images du dataset M4 restent inconnues.
3. `03_enhance.py` a traité dix motifs synthétiques de crêtes (96 × 96) aux échelles ×1, ×2 et ×3. Les planches ont été inspectées visuellement; les crêtes artificielles restent visibles. Pour ces entrées, l'amélioreur retourne un tableau booléen, converti en 0/255 uniquement pour l'affichage.
4. `04_minutiae.py` a été exécuté sur dix motifs synthétiques (256 × 256). Huit images sur dix ont atteint 12 minuties, sans bifurcations; les détections observées étaient concentrées près des bords.
5. `05_pairs_minutiae.py` compare des minuties après alignement par translation des centroïdes et appariement positionnel un-à-un dans une tolérance de 6 pixels. L'orientation n'est pas utilisée; ce prototype n'est pas le matcher final de T09.
6. `06_pairs_sift.py` applique SIFT, le ratio de Lowe à 0,75 et `cv2.estimateAffinePartial2D` avec RANSAC. Le score est le nombre d'inliers divisé par le plus petit nombre de points clés.

### Résultats des contrôles synthétiques

Chaque prototype a été exécuté sur 20 paires de contrôle genuines et 20 paires de contrôle imposteurs générées artificiellement. L'AUC indiquée est calculée par comparaison de tous les scores genuins avec tous les scores imposteurs.

| Prototype | Score moyen genuin | Score moyen imposteur | AUC |
|---|---:|---:|---:|
| Minuties | 1,0000 | 0,0560 | 1,0000 |
| SIFT + RANSAC | 0,6800 | 0,0000 | 1,0000 |

Ces chiffres ne mesurent pas la performance sur des empreintes réelles et ne permettent pas de conclure que SIFT est supérieur.

## Décision T03.7

L'option B (**SIFT + RANSAC**) est retenue provisoirement comme repli. L'option A ne peut être retenue que si le seuil de 12 minuties est atteint sur au moins 80 % des empreintes réelles et si les scores séparent 20 paires genuines de 20 paires imposteurs réelles. Le dataset et les métadonnées de paires de M4 n'étant pas disponibles, ces conditions ne sont pas démontrées. La décision est inscrite dans `docs/decisions.md` et devra être réévaluée après les mesures réelles.

## Limites et suites requises

- Fournir `DATA_DIR` et confirmer avec M4 le dataset, les identifiants sujet/doigt et la méthode de constitution des paires.
- Refaire les essais d'échantillonnage, d'amélioration et d'extraction sur les vraies images; vérifier le seuil de 12 minuties sur au moins 80 % des images.
- Mesurer les scores sur 20 paires genuines et 20 paires imposteurs réelles avant de confirmer l'option A ou B.
- Les données synthétiques utilisées jusqu'ici ne reproduisent pas les variations d'acquisition réelles; les résultats peuvent différer sensiblement sur SOCOFing.
- L'extracteur a émis des avertissements de dépréciation de `scikit-image` (`morphology.square` et clé `"Centroid"`).

## Reproduction des contrôles synthétiques

Depuis la racine du dépôt, sous PowerShell :

```powershell
& .\backend\spikes\fingerprint\.venv\Scripts\python.exe -m py_compile `
  .\backend\spikes\fingerprint\01_inspect_apis.py `
  .\backend\spikes\fingerprint\02_load_samples.py `
  .\backend\spikes\fingerprint\03_enhance.py `
  .\backend\spikes\fingerprint\04_minutiae.py `
  .\backend\spikes\fingerprint\05_pairs_minutiae.py `
  .\backend\spikes\fingerprint\06_pairs_sift.py
& .\backend\spikes\fingerprint\.venv\Scripts\python.exe .\backend\spikes\fingerprint\05_pairs_minutiae.py
& .\backend\spikes\fingerprint\.venv\Scripts\python.exe .\backend\spikes\fingerprint\06_pairs_sift.py
```

Les scripts `02_load_samples.py`, `03_enhance.py` et `04_minutiae.py` nécessitent en plus un dossier de données local défini par `DATA_DIR`. Le chemin du dataset ne doit pas être ajouté à Git.

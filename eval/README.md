# Evaluation biométrique

Les scripts de cette section servent à mesurer les performances du module
multimodal sur les jeux de données locaux LFW et FVC Set B.

Le protocole, les conventions des métriques, les limites et les règles de
confidentialité sont décrits dans [docs/evaluation.md](../docs/evaluation.md).

## Prérequis

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r eval\requirements-eval.txt
```

Définir le chemin local des données sans les ajouter au dépôt :

```powershell
$env:DATA_DIR = "B:\chemin\vers\datasets"
```

La variable peut aussi être définie dans le fichier `.env` à la racine.

## Dossiers

- `cache/` : gabarits et embeddings dérivés, ignoré par Git
- `results/` : sorties d'évaluation; seules les sorties agrégées non identifiantes
  peuvent être proposées au versionnement après revue
- `data/` : données brutes ou locales éventuelles, ignorée par Git

Le cache contient des gabarits biométriques dérivés et doit donc rester local,
ne pas être partagé ni versionné, puis être supprimé après l'évaluation. Il ne
contient pas les images brutes. Supprimer également le cache après toute
modification d'un modèle ou d'un extracteur avant de recalculer les scores.
Les CSV `scores_*.csv` contiennent des scores de similarité et des identifiants
pseudonymisés : ils sont également sensibles et doivent rester locaux, sans être
ajoutés au dépôt.

## Manifeste du jeu de données

`dataset.py` lit `subjects.csv`, au format
`subject_id,split,face_paths,finger_paths`. Les chemins multiples sont séparés
par `;` et sont résolus relativement à `DATA_DIR`. Chaque sujet doit avoir au
moins deux images par modalité. Un sujet présent à la fois dans `dev` et `test`
bloque le chargement afin d'éviter une fuite entre les splits.

## Calcul des scores par paires

```powershell
python -m eval.compute_scores --split dev
```

Le calcul exige un nombre égal d'images visage et empreinte par sujet, appariées
par leur ordre dans le manifeste. Le CSV résultant ne contient que les
identifiants pseudonymes des sujets, des identifiants d'échantillon générés,
les labels et les scores numériques; les chemins d'images restent dans le
manifeste local et le cache.

Après génération de `scores_dev.csv`, régler les poids uniquement sur `dev` :

```powershell
python -m eval.tune_fusion --split dev
```

Le script écrit `fusion_sweep.csv` et met à jour `backend/config/fusion.json`
avec les poids retenus, les bornes min-max, la date, la graine et le nombre de
paires dev. Il refuse explicitement les autres splits.

Après validation du manifeste et des scores de développement, calibrer les
seuils de décision sur les scores fusionnés avec la configuration de fusion
courante :

```powershell
python -m eval.calibrate_thresholds --split dev
```

Le calibrateur refuse les autres splits, vérifie le contenu de
`scores_dev.csv`, respecte la convention `score >= seuil`, puis met à jour
`backend/config/thresholds.json`. Les métadonnées (date, graine, cibles
demandées/effectives, tailles des classes et taux mesurés) sont écrites dans
`eval/results/threshold_calibration.json`, afin de préserver le schéma strict
chargé par T14. Si le nombre de paires imposteurs ne permet pas la résolution
de `FAR_TARGET`, la cible effective est augmentée à au moins `1 / N_impostors`
et cette adaptation est consignée; elle ne signifie pas que la cible initiale
a été respectée.
Le nom canonique évite une sélection accidentelle de `scores_test.csv`, mais ne
prouve pas la provenance du contenu : le format T18.3 actuel n’embarque pas de
marqueur de split.

La configuration reste provisoire tant que `delta` n’a pas été évalué par
T18.8. Le calibrage porte sur les scores fusionnés à deux modalités; il ne
certifie pas les performances des modes unimodaux. Ne lancer ce script qu’avec
des scores dev réels validés; les données biométriques ne doivent pas être
ajoutées au dépôt.

## Courbes ROC, DET et FAR/FRR

Après génération des scores pour le split voulu, produire les trois figures :

```powershell
python -m eval.plots --split dev
```

Le script enregistre `roc_<split>.png`, `det_<split>.png` et
`far_frr_threshold_<split>.png` dans `eval/results/figures/`, à 150 dpi. Chaque
figure compare le visage, l’empreinte et la fusion selon la configuration
courante; si celle-ci est provisoire, la légende de la fusion le signale.

## Identification 1:N

L'évaluation d'identification utilise uniquement `dev` :

```powershell
python -m eval.identification --split dev
```

Avec `SEED`, les sujets sont répartis de façon reproductible entre une galerie
de 80 % des identités et 20 % d'identités inconnues. Le premier échantillon de
chaque sujet galerie forme la galerie; ses autres échantillons sont les sondes
connues. Tous les échantillons des sujets inconnus servent de sondes ouvertes.
Le script calcule CMC aux rangs 1 à 5, FNIR et FPIR, puis écrit uniquement des
métriques agrégées dans `eval/results/identification_dev.json`.

Le calcul exige que `scores_dev.csv` contienne toutes les comparaisons
galerie-sonde requises. Comme T18.3 peut plafonner l'échantillonnage imposteur,
le script échoue explicitement si la couverture est incomplète; augmenter
`MAX_IMPOSTOR_PAIRS` puis régénérer les scores. FNIR/FPIR utilisent le `t_high`
de la configuration T14 actuelle; le résultat indique si cette configuration
est provisoire. `delta` n'est pas appliqué à ces métriques.

## Exécution reproductible

Lancer toutes les étapes de développement dans l'ordre avec une commande :

```powershell
python -m eval.run_all --split dev
```

Le runner lance le calcul des scores, le réglage de fusion, le calibrage des
seuils, les courbes et l'identification dans des processus séparés, puis écrit
les versions d'environnement dans `eval/results/env.txt` et les empreintes
SHA-256 des CSV dans `eval/results/summary.json`. En cas de succès, relancer la
commande et comparer les empreintes SHA-256 affichées; le résumé est réécrit à
chaque exécution. Le runner accepte actuellement uniquement `dev`;
`--split test --frozen` est réservé à T21.

Les données de développement doivent être validées avant l'exécution : le
runner modifie les configurations de fusion et de seuils et ne doit pas servir
à produire une calibration réelle à partir de scores synthétiques. À l'état
actuel, les configurations de fusion et de seuils du dépôt restent
provisoires; aucun résultat réel n'est revendiqué.

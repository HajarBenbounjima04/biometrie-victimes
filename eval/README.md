# Evaluation biométrique

Les scripts de cette section servent à mesurer les performances du module
multimodal sur les jeux de données locaux LFW et FVC Set B.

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
- `results/` : résultats agrégés destinés à être versionnés
- `data/` : données brutes ou locales éventuelles, ignorée par Git

Le cache contient des gabarits biométriques dérivés et doit donc rester local,
ne pas être partagé ni versionné, puis être supprimé après l'évaluation. Il ne
contient pas les images brutes. Supprimer également le cache après toute
modification d'un modèle ou d'un extracteur avant de recalculer les scores.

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

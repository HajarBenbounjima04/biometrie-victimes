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

Le dossier `cache/` ne doit contenir aucune image brute ni donnée biométrique
réutilisable hors du protocole d'évaluation.

## Manifeste du jeu de données

`dataset.py` lit `subjects.csv`, au format
`subject_id,split,face_paths,finger_paths`. Les chemins multiples sont séparés
par `;` et sont résolus relativement à `DATA_DIR`. Chaque sujet doit avoir au
moins deux images par modalité. Un sujet présent à la fois dans `dev` et `test`
bloque le chargement afin d'éviter une fuite entre les splits.

# Protocole d'évaluation biométrique

## Portée et limites

L'évaluation T18 mesure les performances expérimentales des modalités visage et
empreinte, puis de leur fusion. Il s'agit d'un prototype académique : aucune
donnée de victime réelle ni aucune base biométrique gouvernementale ne doit être
utilisée. Les sources, conditions d'usage et limites des jeux publics sont
décrites dans [la documentation des données](./data.md).

Les résultats ne démontrent ni une aptitude au déploiement opérationnel, ni une
conformité réglementaire. Les jeux publics et les sujets chimériques ne
représentent pas les acquisitions corrélées et dégradées d'une situation réelle.
Un résultat chiffré n'est expérimental que s'il provient d'une exécution réelle
sur un jeu autorisé et validé.

## Jeu de données et séparation des splits

Le dépôt ne versionne que le modèle documentaire `eval/subjects.example.csv` :
ses identifiants et chemins sont fictifs, sans identité ni image réelle. Le
manifeste réel `eval/subjects.csv` est **local et ignoré par Git**. Il décrit
les sujets pseudonymisés, leur split (`dev` ou `test`) et les chemins relatifs
des images visage et empreinte. Ces chemins LFW traversent des dossiers portant
les noms des personnes du jeu source ; c'est pourquoi le manifeste réel ne doit
jamais être versionné. Le retrait du manifeste du suivi Git ne l'efface pas des
commits déjà présents dans l'historique.

Le manifeste réel peut être généré localement sans copier d'image avec :

```powershell
python -m eval.prepare_dataset --data-dir ./datasets
```

Les chemins sont résolus sous `DATA_DIR`, défini dans l'environnement ou dans
le fichier `.env` à la racine (à créer localement à partir de `.env.example`,
qui contient `DATA_DIR=./datasets`). Un `DATA_DIR` relatif issu de
l'environnement ou de `.env` est résolu par rapport à la racine du projet ; un
chemin absolu reste inchangé. La variable d'environnement est prioritaire sur
`.env`. L'option CLI explicite `--data-dir` suit la convention du répertoire
courant. Les images restent hors du dépôt.

La séparation `dev`/`test` se fait par identité : un même sujet ne doit jamais
apparaître dans les deux splits. Les décisions de réglage et de calibration
s'appuient uniquement sur `dev`. Le runner T18 n'accepte que `dev`; une
évaluation finale `test --frozen` relève de T21 et ne doit modifier aucun poids,
seuil ou autre paramètre.

Pour l'identification ouverte T18.8, les seules identités `dev` sont réparties
de façon déterministe avec `SEED` : 80 % forment la galerie et 20 % sont
inconnues de la galerie. Un échantillon de chaque identité de galerie sert de
référence; ses autres échantillons sont des sondes connues. Tous les échantillons
des identités inconnues sont des sondes ouvertes.

## Calcul des scores par paires

`python -m eval.compute_scores --split dev` extrait les gabarits et embeddings,
les met en cache localement, puis calcule :

- les paires génuines : deux échantillons différents du même sujet ;
- les paires imposteurs : des échantillons de sujets distincts, sélectionnés
  avec `SEED` et plafonnés par `MAX_IMPOSTOR_PAIRS`.

Les images visage et empreinte d'un sujet sont appariées par leur ordre dans le
manifeste. Le fichier `eval/results/scores_dev.csv` comporte les colonnes
`subject_a, sample_a, subject_b, sample_b, label, face_score, fp_score`.
Les échantillons reçoivent des identifiants générés; les chemins d'image ne
sont pas écrits dans ce CSV. Les scores visage sont bornés dans `[-1, 1]` et
les scores d'empreinte dans `[0, 1]`.

Le cache contient des représentations biométriques dérivées. Il doit rester
local, ne pas être partagé ou versionné, et être supprimé après l'évaluation ou
après tout changement d'extracteur. Le CSV de paires contient des scores de
similarité et des pseudonymes : il doit lui aussi rester local et ne pas être
ajouté au dépôt.

## Fusion et métriques de vérification

La convention commune est **score élevé = plus similaire**; un score est accepté
si `score >= seuil`.

`eval.tune_fusion` ajuste séparément les normalisateurs min-max sur l'ensemble
des scores visage et empreinte du CSV `dev`, puis balaie le poids visage de 0 à
1 par pas de 0,05. Le poids complémentaire est attribué à l'empreinte. Le choix
minimise l'EER; en cas d'égalité, le poids le plus proche de 0,5 est retenu.
Les bornes des normalisateurs sont calculées sur les scores dev, pas sur le
split test. Le balayage est enregistré dans
`eval/results/fusion_sweep.csv`. Après un réglage réussi sur des scores dev
réels validés, le script écrit les poids, les bornes, la date, la graine et la
taille du jeu dans `backend/config/fusion.json`, avec `provisional: false`.

Pour un seuil donné :

- `FAR = imposteurs acceptés / nombre d'imposteurs` ;
- `FRR = genuines rejetées / nombre de paires génuines`.

Le seuil est inclus dans la zone acceptée (`score >= seuil`). L'EER est obtenue
par interpolation linéaire au croisement de FAR et FRR. Les courbes ROC, DET et
FAR/FRR en fonction du seuil comparent visage, empreinte et fusion selon la
configuration chargée.

Les cibles `FAR_TARGET` et `FRR_TARGET` valent chacune `0.01` par défaut et
peuvent être remplacées par des variables d'environnement. Le calibrateur
choisit le plus petit `t_high` respectant la cible FAR effective et le plus
grand `t_low < t_high` respectant la cible FRR effective. La convention reste
`score >= seuil` et les seuils vérifient `0 <= t_low < t_high <= 1`. La
résolution empirique est `1 / nombre_de_paires_imposteurs` pour la FAR et
`1 / nombre_de_paires_genuines` pour la FRR. Si une cible non nulle est
inférieure à cette résolution, la cible effective est portée au moins à la
résolution correspondante; cette adaptation est consignée et ne signifie pas
que la cible initiale a été atteinte. Avec 67 imposteurs et 11 genuines sur
DEV, ces résolutions sont environ 1,49 % et 9,09 %; les taux observés sur un
si petit échantillon ne garantissent pas les taux de généralisation.

Le schéma de seuils T14 ne permet pas d'y ajouter les métadonnées de calibration.
Celles-ci sont donc écrites séparément dans
`eval/results/threshold_calibration.json` (date, graine, cibles, résolutions,
tailles, valeurs calculées, limites). Après calibration sur les scores DEV
réels, `backend/config/thresholds.json` porte `provisional: false`. La marge
d'identification `delta` reste en revanche provisoire : T18.8 calcule CMC,
FNIR et FPIR, mais ne calibre pas cette marge; `threshold_calibration.json`
porte `delta_provisional: true`, `low_sample_size: true` et
`production_ready: false`, sans modifier `single_modality_bump`. Le gel des
paramètres relève de T21.1.

## Identification 1:N

`eval.identification` calcule le CMC aux rangs 1 à 5 pour les sondes connues.
Pour les sondes ouvertes, il calcule FNIR et FPIR à partir de `t_high` chargé
depuis la configuration T14. Il exige que le CSV contienne toutes les paires
galerie-sonde nécessaires; une couverture incomplète interrompt le calcul au
lieu de produire des métriques partielles. `delta` n'est pas appliquée à ces
métriques. Le fichier produit, `eval/results/identification_dev.json`, contient
des métriques agrégées et les indications de configuration provisoire.

## Exécution reproductible

Depuis la racine du dépôt, installer les dépendances d'évaluation et configurer
`DATA_DIR` selon les instructions de [eval/README.md](../eval/README.md). Après
validation du manifeste et disponibilité des données locales autorisées, lancer
le pipeline de développement complet :

```powershell
python -m eval.run_all --split dev
```

Le runner exécute les étapes de calcul des scores, réglage de fusion,
calibration des seuils, génération des courbes et identification dans des
processus séparés. Il écrit `eval/results/env.txt` avec les versions pertinentes
de l'environnement et `eval/results/summary.json` avec le split, la graine, les
étapes et les empreintes SHA-256 de `scores_dev.csv` et `fusion_sweep.csv`.
Relancer la commande et comparer les empreintes affichées par les deux
exécutions; le résumé est réécrit à chaque exécution, donc sauvegarder sa
première copie hors des sorties du dépôt si une comparaison des fichiers est
souhaitée.

Ne pas lancer le runner comme substitut à une validation du jeu de données. Il
modifie les configurations de fusion et de seuils et produit des sorties à
partir des données qui lui sont fournies.

## Confidentialité et versionnement

- Les images, gabarits, embeddings et contenus de `eval/cache/` restent locaux
  et ne sont jamais ajoutés à Git.
- Le manifeste réel `eval/subjects.csv` est local et ignoré par Git : ses
  chemins LFW révèlent les identités du jeu source. Seul le modèle fictif
  `eval/subjects.example.csv` est versionné. Retirer le manifeste du suivi Git
  ne purge pas les noms déjà présents dans l'historique antérieur.
- Les fichiers `eval/results/scores_*.csv` contiennent des scores biométriques
  dérivés et des pseudonymes; ils sont ignorés par Git et ne doivent pas être
  versionnés, même si les identifiants ne sont pas directement nominatifs.
- Ne pas versionner de chemins locaux, de correspondances entre pseudonymes et
  identités, ni de données réelles. Avant tout commit, examiner les fichiers
  préparés avec `git diff --staged` et `git diff --staged --name-only`.
- Seuls des résultats agrégés non identifiants peuvent être proposés au
  versionnement après revue. Vérifier également les droits d'usage des jeux
  publics dans [docs/data.md](./data.md).

## État des résultats

Les sorties de développement ont été produites sur `dev` uniquement.
`backend/config/fusion.json` et `backend/config/thresholds.json` portent
`provisional: false`, avec leurs métadonnées de limites séparées. Les seuils
ont été calibrés sur 78 paires DEV (11 genuines, 67 imposteurs); les cibles
effectives ont été adaptées aux résolutions empiriques (environ 1,49 % pour la
FAR et 9,09 % pour la FRR), la marge `delta` reste provisoire et ces paramètres
ne sont ni prêts pour la production ni gelés avant T21.1. Aucune métrique sur
le split `test` n'est revendiquée et aucune donnée `test` n'a été lue pour ces
calibrations.

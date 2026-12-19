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

Définir le chemin local des données sans les ajouter au dépôt. Créer un
fichier `.env` local (ignoré par Git) à partir de `.env.example` :

```powershell
Copy-Item .env.example .env
```

`.env.example` contient déjà `DATA_DIR=./datasets`. Lorsque `DATA_DIR` provient
de l'environnement ou du fichier `.env`, un chemin relatif est résolu par
rapport à la racine du projet, même si la commande est lancée depuis un autre
répertoire ; un chemin absolu reste inchangé. La variable d'environnement
`DATA_DIR` est prioritaire sur la valeur du fichier `.env`.
Il est aussi possible de définir directement la variable sans créer `.env` :

```powershell
$env:DATA_DIR = "B:\chemin\vers\datasets"
```

## Dossiers

- `cache/` : gabarits et embeddings dérivés, ignoré par Git
- `results/` : sorties d'évaluation; seules les sorties agrégées non identifiantes
  peuvent être proposées au versionnement après revue. Les fichiers de scores
  bruts `scores_*.csv` sont explicitement ignorés par Git.
- `data/` : données brutes ou locales éventuelles, ignorée par Git

Le cache contient des gabarits biométriques dérivés et doit donc rester local,
ne pas être partagé ni versionné, puis être supprimé après l'évaluation. Il ne
contient pas les images brutes. Supprimer également le cache après toute
modification d'un modèle ou d'un extracteur avant de recalculer les scores.
Les CSV `scores_*.csv` contiennent des scores de similarité et des identifiants
pseudonymisés : ils sont également sensibles et doivent rester locaux, sans être
ajoutés au dépôt.

## Manifeste du jeu de données

Le dépôt versionne uniquement le modèle documentaire
`eval/subjects.example.csv`, au format
`subject_id,split,face_paths,finger_paths`. Ses chemins sont fictifs et ne
correspondent à aucune image réellement disponible ; ses identifiants et
chemins ne désignent aucune personne. Les chemins multiples sont séparés par
`;`.

Le manifeste réel `eval/subjects.csv` reste **local et ignoré par Git** : les
noms de dossiers LFW qu'il référence permettent d'identifier les personnes du
jeu source et ne doivent pas être versionnés. Pour un premier clone, générer le
manifeste local à partir du jeu de données configuré via `DATA_DIR` :

```powershell
python -m eval.prepare_dataset --data-dir ./datasets
```

L'option explicite `--data-dir` suit la convention CLI : un chemin relatif y
est résolu par rapport au répertoire courant. Lancer la commande depuis la
racine avec `./datasets`, ou fournir un chemin absolu depuis un autre
répertoire.

`prepare_dataset.py` écrit `eval/subjects.csv` de façon déterministe avec
`SEED=42`, sans copier d'image, et valide les chemins, les échantillons et la
séparation `dev`/`test`. Le retrait de `eval/subjects.csv` du suivi Git ne
supprime ni le fichier local ni les noms déjà présents dans l'historique des
commits antérieurs.

`dataset.py` lit `eval/subjects.csv`. Les chemins relatifs sont résolus
relativement à `DATA_DIR`. Chaque sujet doit avoir au moins deux images par
modalité. Un sujet présent à la fois dans `dev` et `test` bloque le chargement
afin d'éviter une fuite entre les splits.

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
`backend/config/thresholds.json` : `t_high` est le plus petit seuil tel que
`FAR <= cible effective` et `t_low` le plus grand seuil strictement inférieur à
`t_high` tel que `FRR <= cible effective`, avec
`0 <= t_low < t_high <= 1`. Les métadonnées (date, graine, cibles
demandées/effectives, résolutions, tailles des classes, seuils calculés, taux
mesurés, limites) sont écrites dans `eval/results/threshold_calibration.json`,
afin de préserver le schéma strict chargé par T14. Les seuils réels produits
sur DEV portent `provisional: false` dans `thresholds.json`, tandis que les
limites sont consignées dans les métadonnées séparées.

Le nombre de paires fixe la résolution empirique : une erreur vaut
`1 / N_impostors` pour la FAR et `1 / N_genuines` pour la FRR. Avec 67 paires
imposteurs et 11 paires genuines sur DEV, les résolutions sont respectivement
`1/67` (environ 1,49 %) et `1/11` (environ 9,09 %). Si une cible non nulle est
inférieure à cette résolution, elle n'est pas empiriquement estimable : la
cible effective est augmentée au moins jusqu'à la résolution et l'adaptation
est consignée. Cela ne signifie pas que la cible initiale a été respectée et
aucun taux de généralisation n'est garanti. Le nom canonique évite une
sélection accidentelle de `scores_test.csv`, mais ne prouve pas la provenance du
contenu : le format T18.3 actuel n'embarque pas de marqueur de split.

La marge `delta` reste provisoire (`delta_provisional: true`) : T18.8 ne
calibre pas de marge d'identification et aucune valeur calibrée n'est
disponible. La valeur existante est conservée et `single_modality_bump` n'est
pas modifié. Le calibrage porte sur les scores fusionnés à deux modalités; il
ne certifie pas les performances des modes unimodaux et les seuils ne sont ni
validés pour la production ni gelés avant T21.1. Ne lancer ce script qu'avec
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
SHA-256 des CSV dans `eval/results/summary.json`.

Le mode d'évaluation finale, sans aucun réglage ni calibration, est :

```powershell
python -m eval.run_all --split test --frozen
```

Il vérifie d'abord les empreintes SHA-256 exactes de `fusion.json` et
`thresholds.json` par rapport au gel T21.1, puis exécute uniquement le calcul
des scores, les courbes, l'identification, les métriques de vérification, la
comparaison des modalités et l'évaluation de robustesse dans
`eval/results/test/`. Le résumé `run_summary.json` et `env.txt` sont réécrits à
chaque exécution ; relancer la commande et comparer les empreintes des scores,
exclusions, métriques, identification, comparaison, robustesse et figures pour
vérifier la reproductibilité. Sans `--frozen` sur `test`, ou avec `--frozen`
sur `dev`, le runner refuse l'exécution. Le CSV `scores_test.csv` reste ignoré
par Git.

L'étape de comparaison (`python -m eval.compare_modalities`) produit
`eval/results/test/comparison.csv`, `comparison.md` et les figures superposées
`comparison_roc.png` et `comparison_det.png`. Elle calcule EER, AUC, FAR/FRR à
`t_high`, FRR à la FAR cible et le gain relatif de fusion, avec un bootstrap par
sujet de 1 000 tirages à graine fixe. Si l'effectif TEST ne permet pas une
estimation inter-sujets fiable (un seul sujet genuines, tirages indéfinis),
les intervalles de confiance restent explicitement vides dans le CSV et le
rapport Markdown signale l'insuffisance au lieu d'inventer une précision.

L'étape de robustesse (`python -m eval.robustness`) applique en mémoire, aux
seuls échantillons TEST présents dans `scores_test.csv`, 21 niveaux de
dégradation fixés avant exécution : flou gaussien, bruit gaussien,
occultation partielle et JPEG basse qualité pour le visage ; recadrage centré,
bruit gaussien et rotation pour l'empreinte. Elle écrit
`eval/results/test/robustness.csv`, `robustness.json`, `robustness.md` et les
figures `robustness_face.png`, `robustness_fingerprint.png`,
`robustness_fusion.png`. Les images originales ne sont jamais modifiées et
aucune image dégradée n'est écrite sur disque. Les conditions où l'extraction
échoue après dégradation sont comptées par code d'erreur et leur EER reste
vide (`N/A`). SOCOFing est absent localement et n'est donc pas évalué.

## Analyse de sous-groupes et biais

L'analyse T21.6 ne s'appuie que sur des métadonnées explicitement présentes dans
le manifeste ou dans un fichier optionnel `eval/subject_metadata.csv`
(`subject_id,<dimensions>`). Les noms de personnes LFW, les noms de doigts FVC,
les chemins et les identifiants ne sont jamais utilisés pour inférer un
attribut :

```powershell
python -m eval.bias --manifest eval/subjects.csv --scores eval/results/test/scores_test.csv --output-dir eval/results/test
```

Le rapport agrégé `bias.json` / `bias.md` inventorie les colonnes réellement
présentes. Sans métadonnées démographiques réelles, il l'écrit explicitement :
l'absence de données ne démontre pas l'absence de biais.

## Scénario d'attaque mono-modalité

L'expérience T21.7 mesure, au niveau des scores TEST gelés, un attaquant qui
possède une modalité authentique de la victime et une modalité imposteur, ainsi
que les références genuine/genuine et imposteur/imposteur :

```powershell
python -m eval.single_modality_attack --scores eval/results/test/scores_test.csv --output-dir eval/results/test --figures-dir eval/results/test/figures
```

Le script applique les bornes min-max et les seuils du gel T21.1 sans les
modifier, puis analyse tous les réglages de poids de 0 à 1 par pas de 0,05.
Les sorties agrégées `attack_single_modality.json`, `.csv`, `.md` et la figure
`figures/attack_single_modality.png` ne contiennent aucune identité. Il s'agit
d'une simulation de scores (produit cartésien, hypothèse d'indépendance), pas
d'une attaque de présentation : le liveness n'est pas implémenté en V1.

## Résumé TEST consolidé et rapport final

Le résumé unique et le rapport `docs/evaluation.md` sont générés depuis les
artefacts TEST figés :

```powershell
python -m eval.build_summary --test-dir eval/results/test --summary eval/results/test/summary.json --evaluation docs/evaluation.md
```

`eval/results/test/summary.json` agrège métriques de vérification, bootstrap,
identification, robustesse, biais, attaque mono-modalité, cohérence API/latence,
paramètres et empreintes des artefacts. `docs/evaluation.md` est rendu
exclusivement depuis ce JSON (source unique de vérité) et couvre le plan imposé
en dix sections ainsi que toutes les limites obligatoires.

## Validation API, confidentialité et latence

La validation API T21.5 s'exécute dans un processus dédié (elle refuse de
démarrer si `app.core.db` est déjà importé) et crée une base SQLite temporaire
isolée, supprimée à la sortie :

```powershell
python -m eval.api_consistency --scores eval/results/test/scores_test.csv --dataset-csv eval/subjects.csv --output-dir eval/results/test
```

Le script vérifie d'abord les empreintes du gel, puis interroge `/verify` et
`/identify` via `TestClient` avec un opérateur `IDENTIFIER` temporaire et
`ENV=test` / `challenge_stub` (aucun défi cryptographique réel, aucun réseau).
Il compare les scores, modes et zones API aux calculs hors ligne directs et
recoupe les scores stockés dans `scores_test.csv` ; il couvre les erreurs
d'acquisition (`PROBE_MISSING`, `FACE_DECODE_ERROR`, `FACE_NONE`,
`FP_DECODE_ERROR`, `FP_LOW_CONTRAST`), l'absence d'authentification et les
cas mono-modaux. Chaque réponse est scannée pour détecter clés interdites,
identités, chemins d'image et jetons longs ; seuls des compteurs agrégés sont
écrits dans `api_consistency.json` et `api_consistency.md`.

La latence cible (`< 3 s` en 1:1, `< 5 s` en 1:N) est contrôlée sur une sonde
mono-modale visage contre 502 références actives dont 500 gabarits synthétiques
dupliqués explicitement non biométriques (graine fixe). Le profil bimodal est
mesuré une fois à titre informatif : l'extraction d'empreinte du module M2 figé
ajoute plusieurs secondes sur ce poste et sort du périmètre des cibles.

Les données de développement doivent être validées avant l'exécution : le
runner modifie les configurations de fusion et de seuils et ne doit pas servir
à produire une calibration réelle à partir de scores synthétiques. Les
configurations actuelles ont été produites sur DEV, avec un faible effectif et
des limites statistiques documentées, puis gelées en T21.1 ; elles ne sont pas
prêtes pour la production.

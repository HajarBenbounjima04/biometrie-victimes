# Jeux de données biométriques : sources, conditions d'usage et limites (`T04`)

> **Rôle :** M4 (Frontend & conformité) · **Tâches :** `T04.2` (sources & licences) et `T04.6` (limites méthodologiques)
> **Décision associée :** [`docs/decisions.md`](./decisions.md) (`T04.1`, 2026-12-04)

---

## 1. Sources retenues et conditions d'utilisation

Le prototype utilise deux jeux de données publics distincts stockés **exclusivement en local** via la variable d'environnement `DATA_DIR` (aucune image ni archive n'est versionnée dans Git).

### 1.1 Visage — Labeled Faces in the Wild (`lfw_funneled`)

- **Nom officiel :** Labelled Faces in the Wild (LFW) Dataset `lfw_funneled`
- **URL officielle :** <https://www.kaggle.com/datasets/jessicali9530/lfw-dataset> 
- **Structure utilisée (✅ vérifié dans `docs/decisions.md`) :**
  - 5 749 personnes au total, dont 610 disposant d'au moins 4 images `.jpg` (`<Nom>_<0001>.jpg`, `250 × 250` px RGB).
- **Licence et conditions d'usage (✅ vérifié sur la page officielle / ❓ points juridiques à confirmer) :**
  - Le site officiel de LFW **ne publie pas de licence logicielle ou Creative Commons explicite** : le jeu est mis à disposition par les chercheurs uniquement à des fins de **recherche académique, d'évaluation et de benchmark non commercial**.
  - Les images proviennent de photographies de presse / web de personnalités publiques ; les droits d'auteur des photographies sources appartiennent à leurs détenteurs respectifs.
- **Ce qui est autorisé / interdit dans ce projet :**
  - ✅ **Autorisé :** usage expérimental local via `DATA_DIR` pour l'évaluation académique du pipeline visage et de la fusion multimodale.
  - ❌ **Interdit :** redistribution des archives/images, poussée dans le dépôt Git, usage commercial, publication d'exemples de visages dans le rapport final sans vérification juridique préalable.

---

### 1.2 Empreintes digitales — FVC2000 / FVC2002 / FVC2004 Set B (`DB1_B..DB3_B`)

- **Nom officiel :** Fingerprint Verification Competition (FVC) — éditions **FVC2000**, **FVC2002** et **FVC2004**, sous-ensembles **Set B** (`DB1_B`, `DB2_B`, `DB3_B`)
- **URLs officielles :**
  - <http://bias.csr.unibo.it/fvc2000/>
  - <http://bias.csr.unibo.it/fvc2002/>
  - <http://bias.csr.unibo.it/fvc2004/>
  - *(Biometric System Laboratory, Université de Bologne ; les jeux complets Set A + Set B sont désormais diffusés en matériel supplémentaire du *Handbook of Fingerprint Recognition*, 3e éd., Springer, 2022)*
- **Structure utilisée (✅ vérifié dans `docs/decisions.md`) :**
  - 90 doigts distincts × 8 impressions réelles par doigt (`.tif` niveaux de gris 8 bits, `<id_doigt>_<1..8>.tif`, résolutions de `256 × 364` à `640 × 480` px).
  - *Note sur le choix par rapport à SOCOFing :* SOCOFing ne contient qu'une seule impression réelle par doigt complétée par des altérations synthétiques (paires génuines artificiellement optimistes), d'où le choix de FVC Set B à confirmer avec M3.
- **Licence et conditions d'usage :**
  - Diffusion destinée à l'évaluation et au réglage de paramètres en recherche académique, sous réserve de **citation des publications officielles FVC / BioLab**.
  - ❌ **Interdit :** redistribution ou hébergement miroir non autorisé des archives brutes, inclusion d'images dans Git.

---

### 1.3 Règles strictes de gestion des données (`DATA_DIR`)

1. **Aucune donnée dans Git :** `.gitignore` exclut les images et archives ; `git diff --staged` doit être vérifié avant chaque commit.
2. **Chemin local uniquement :** le chemin racine est configuré localement dans `.env` via `DATA_DIR` (créé à partir de `.env.example`, jamais versionné) ou par variable d'environnement, jamais codé en dur dans les scripts. Un `DATA_DIR` relatif est résolu par rapport à la racine du projet ; la variable d'environnement est prioritaire sur `.env`.
3. **Manifeste local sans versionnement des identités :** seul le modèle fictif `eval/subjects.example.csv` est versionné. Le manifeste réel `eval/subjects.csv` est local et ignoré par Git, car ses chemins relatifs LFW peuvent révéler les identités du jeu source ; il est généré avec `python -m eval.prepare_dataset`. Le retrait du suivi Git ne supprime pas les noms déjà présents dans l'historique des commits antérieurs. Les fichiers de scores bruts `eval/results/scores_*.csv` sont également ignorés.

---

## 2. Limites méthodologiques des données (`T04.6`)

Les métriques produites par la plateforme (FAR, FRR, EER) doivent être interprétées en tenant compte des limites suivantes :

1. **Sujets chimériques (indépendance artificielle) :**
   - Chaque sujet de `eval/subjects.csv` associe aléatoirement un visage LFW et un doigt FVC appartenant à deux individus différents.
   - Cette indépendance artificielle entre modalités peut **surestimer le gain de la fusion multimodale** par rapport à des acquisitions réelles corrélées (âge, état physique, conditions de capture).
2. **Taille réduite de l'échantillon :**
   - La cible de **60 sujets chimériques** (30 `dev` / 30 `test`, ≥ 4 échantillons par modalité) suffit pour valider un prototype académique et comparer les modalités, mais reste statistiquement limitée pour estimer avec précision des taux d'erreur très faibles (ex. FAR < 0,1 %).
3. **Images non représentatives d'une catastrophe naturelle :**
   - Les images LFW sont des photographies de presse centrées et non dégradées ; les empreintes FVC Set B sont acquises sur capteurs propres en laboratoire.
   - Elles ne reproduisent ni les dégradations sévères (poussière, humidité, lésions, occultations, faible luminosité), ni les conditions d'identification post-catastrophe (victimes blessées ou décédées).
4. **Hétérogénéité multi-capteurs (FVC Set B) :**
   - Le regroupement de `DB1_B..DB3_B` sur FVC2000/2002/2004 mélange **9 capteurs/protocoles différents** (optiques, capacitifs, synthétiques selon les bases, résolutions de `256 × 364` à `640 × 480` px), ce qui peut influencer les scores d'appariement selon le sous-ensemble.
5. **Visages de personnes réelles dans LFW (précaution juridique) :**
   - Bien que LFW soit un jeu public de recherche composé de photographies de presse, il représente des **personnes réelles**.
   - **Formulation prudente (❓ à confirmer) :** cet usage s'inscrit exclusivement dans le cadre d'un **prototype académique expérimental** sans déploiement opérationnel ni base nationale. Aucune conformité réglementaire (notamment vis-à-vis de la loi 09-08) n'est revendiquée à ce stade.
6. **Aucune donnée de victimes réelles :**
   - Le système n'utilise aucune donnée biométrique de victimes réelles ni aucune base gouvernementale.

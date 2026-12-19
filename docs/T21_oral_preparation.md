# Préparation orale T21 — 16 réponses fondées sur le code et les résultats

> **Source de vérité des chiffres :** `eval/results/summary.json`, agrégé depuis
> les artefacts TEST figés. Les valeurs de configuration et de calibration
> proviennent du même résumé (`freeze`). Ce document ne contient aucune donnée
> biométrique brute, identité, image, gabarit ni chemin d'image.

## 1. Comment fonctionne la reconnaissance du visage ?

Le module `backend/app/biometrics/face/` décode l'image en mémoire (signature
JPEG/PNG, taille maximale 5 Mo, côtés entre 32 et 4096 px), puis applique
InsightFace `buffalo_l` (détection SCRFD et embedding ArcFace 512-d normalisé
L2). Un visage absent, multiple, trop petit ou flou est rejeté par les contrôles
de qualité (`FACE_NONE`, `FACE_MULTIPLE`, `FACE_TOO_SMALL`, `FACE_BLURRY`). Le
score de comparaison est la similarité cosinus dans `[-1, 1]`. Aucune image
n'est écrite sur disque et le gabarit est stocké chiffré, jamais en clair.

## 2. Comment fonctionne l'empreinte, et utilise-t-on les minuties ?

Le module `backend/app/biometrics/fingerprint/` normalise l'image en niveaux de
gris, vérifie un contrôle qualité (contraste, surface texturée, cohérence
d'orientation des crêtes) puis améliore l'image. L'extraction retenue est
**SIFT + RANSAC** : au moins 12 points clés et au plus 80 descripteurs de 128
dimensions ; l'appariement est symétrique avec le ratio de Lowe `0,75`, puis
`RANSAC` estime une transformation affine partielle et le score vaut le nombre
d'inliers divisé par le plus petit nombre de points clés, borné dans `[0, 1]`.
Le prototype « minuties » testé en T03 a été écarté après mesure sur `dev`
(AUC `0,625` contre `0,9825` pour SIFT), et les minuties ne sont donc pas le
matcher final. Le contrôle qualité est très sélectif : sur TEST, `114`
échantillons sont exclus en `FP_LOW_CONTRAST`. L'extraction d'empreinte coûte
environ `3,9 s` sur ce poste, ce qui explique le profil bimodal hors cible de
latence.

## 3. Comment les scores sont-ils normalisés et fusionnés ?

Chaque score est ramené dans `[0, 1]` par normalisation min-max avec les bornes
gelées : visage `[-0.12879714531549702, 0.780049906986455]`, empreinte
`[0.0, 0.05]` ; toute valeur hors bornes est écrêtée. Si les deux modalités
sont présentes, le score fusionné est la somme pondérée
`S = w_visage * s'_visage + w_empreinte * s'_empreinte` avec les poids gelés
`0,65` et `0,35`, puis borné dans `[0, 1]`. Si une seule modalité est fournie,
son score normalisé est utilisé seul **sans appliquer son poids** ; si aucune
modalité n'est disponible, la fusion échoue explicitement. Les valeurs non
finies sont rejetées.

## 4. Comment les poids de fusion ont-ils été choisis ?

Uniquement sur le split `dev`, avec `78` paires de calibration (`11` genuines et
`67` imposteurs) et la graine `42`. Le réglage a retenu `0,65` pour le visage et
`0,35` pour l'empreinte, version `dev-tuned-2026-12-18`, avec
`provisional: false`. Aucun score TEST n'a servi à choisir ces poids. Les
empreintes SHA-256 des fichiers `fusion.json` et `thresholds.json` sont
vérifiées avant toute exécution TEST.

## 5. Pourquoi ne pas ajuster les paramètres sur TEST ?

Parce que TEST est un jeu de tenue à l'écart : toute modification après le gel
détruirait la validité de la mesure finale. Le gel T21.1 a figé les poids, les
bornes, les seuils, `delta` et le bump mono-modal ; `eval/freeze_guard.py`
refuse toute exécution si les fichiers de configuration ne correspondent pas
exactement aux SHA-256 attendus. Les scripts de réglage (`tune_fusion`,
`calibrate_thresholds`) refusent tout split autre que `dev`, et le runner TEST
`--split test --frozen` n'exécute aucune étape de tuning ou de calibration. Une
anomalie constatée sur TEST est documentée, jamais compensée par un nouveau
réglage.

## 6. Quels sont les seuils de décision et la zone REVIEW ?

Les seuils gelés sont `t_low = 0.43517487228837165` et
`t_high = 0.4351748722883717`, avec `delta = 0.05` et
`single_modality_bump = 0.1`. Pour un score bimodal, `REJECT` si `S < t_low`,
`REVIEW` si `t_low <= S < t_high`, `ACCEPT` si `S >= t_high` ; en mode
mono-modal, le seuil haut augmente de `0.1` (plafonné à `1`). En 1:N, le
premier candidat est marqué ambigu si la marge avec le deuxième est inférieure
à `delta`. Point critique : `t_low` et `t_high` ne diffèrent que d'une ULP
(`5.551115123125783e-17`), donc la zone REVIEW est **quasi inexistante**. La
calibration DEV visait FAR et FRR `0,01`, mais les résolutions empiriques
(`1/67` pour la FAR et `1/11` pour la FRR) ont imposé des cibles effectives
`0.014925373134328358` et `0.09090909090909091` ; `delta` reste provisoire,
`low_sample_size: true`, `production_ready: false`. Ces seuils ne sont pas
validés pour la production.

## 7. Quels sont les résultats 1:1 sur TEST ?

L'effectif TEST valide est de `4` échantillons, `2` sujets, `3` paires
genuines et `3` paires imposteurs, après `116` exclusions sur `120` échantillons
tentés. Les EER sont : visage `0.000000`, empreinte `0.250000`, fusion
`0.000000` ; les AUC sont `1.000000`, `0.833333` et `1.000000`. À `t_high`, la
FAR vaut `0.000000` pour les trois et la FRR vaut `0.666667` (visage),
`1.000000` (empreinte) et `0.333333` (fusion). À la FAR cible effective, la
FRR vaut `0.000000`, `0.328358` et `0.000000`. Ces chiffres sont purement
descriptifs : une seule erreur modifie fortement chaque taux, et le bootstrap
par sujet ne retient que `494` tirages valides sur `1000` (`506` indéfinis) ;
aucun intervalle de confiance n'est rapporté car un seul sujet fournit toutes
les paires genuines.

## 8. La fusion apporte-t-elle un gain de performance ?

Sur cet échantillon TEST, **aucun gain d'EER n'est démontré** : la meilleure
modalité seule est le visage avec une EER `0.000000`, la fusion obtient aussi
`0.000000`, soit une différence absolue de `0.000000`. La réduction relative
vs empreinte vaut `1.000000`, mais elle est indéterminée vs visage et vs
meilleure modalité seule car leur EER de référence est nulle. La fusion améliore
en revanche le FRR à `t_high` (`0.333333` contre `0.666667` pour le visage et
`1.000000` pour l'empreinte). Il ne faut pas conclure à une absence générale de
gain : le très faible effectif, le plancher EER du visage, la résolution
grossière et le caractère chimérique des sujets peuvent au contraire surestimer
un gain futur. Les intervalles de confiance ne permettant pas de trancher.

## 9. Pourquoi l'identification 1:N n'est-elle pas publiée sur TEST ?

Parce que l'effectif est insuffisant : l'identification ouverte exige au moins
deux échantillons valides et contigus par sujet, alors que TEST ne compte que
`4` échantillons valides pour `2` sujets et `6` paires comparées. Le rapport
`identification_test.json` porte donc explicitement `available: false`, avec
le motif publié. Aucun CMC, FNIR ou FPIR n'est calculé ni revendiqué ; le
balayage 1:N du prototype est linéaire et reste expérimental.

## 10. Que montrent les tests de robustesse ?

`22` conditions ont été évaluées : la ligne de base et `21` dégradations
synthétiques appliquées en mémoire (flou, bruit, occultation, JPEG pour le
visage ; recadrage, bruit, rotation pour l'empreinte), sans écrire d'image
dégradée ni modifier les paramètres gelés. `10` conditions n'ont pas d'EER
estimable (`N/A`) faute de paires genuines/imposteurs suffisantes après
exclusions ; cela concerne notamment le flou `1.5/3/6`, le bruit visage `60`,
l'occultation `20 %/35 %`, le bruit empreinte `40` et les rotations
`5/15/30°`. Les conditions encore valides restent descriptives (par exemple
bruit visage `15`, occultation `10 %`, JPEG `30` et `15` : EER visage et fusion
`0.000000`, empreinte `0.250000`). SOCOFing est absent localement
(`available: false`, `evaluated: false`) ; les dégradations sont simulées sur
des images publiques non dégradées et ne représentent ni acquisitions réelles
dégradées ni conditions de catastrophe.

## 11. Peut-on conclure quelque chose sur les biais ou l'équité ?

Non. L'inventaire des métadonnées réelles ne trouve que les colonnes du
manifeste (`subject_id`, `split`, `face_paths`, `finger_paths`) : aucune
dimension démographique ou de sous-groupe, aucun fichier explicite
`subject_metadata.csv`, aucune métadonnée LFW/FVC optionnelle. `bias.json`
indique donc `subgroups_available: false`, `0` dimension détectée et `0`
analysée. Aucun attribut n'a été inféré depuis les noms, chemins, identifiants
ou scores, ce qui serait méthodologiquement inacceptable. **L'absence de
données n'équivaut pas à l'absence de biais** : aucune garantie d'équité n'est
revendiquée, et même avec des métadonnées explicites, `4` échantillons pour
`2` sujets seraient statistiquement insuffisants.

## 12. Que mesure exactement le scénario d'attaque mono-modalité ?

C'est une mesure expérimentale **au niveau des scores**, pas une attaque
physique. Pour chaque réglage de poids (balayage de `0` à `1` par pas de
`0,05`, seuils gelés inchangés), `eval/single_modality_attack.py` croise par
produit cartésien les scores disponibles (`9` essais par scénario) pour simuler
un visage authentique + empreinte imposteur, et l'inverse, en regard des
références genuine/genuine et imposteur/imposteur. Au réglage gelé `0,65/0,35`,
les deux attaques simulées ont `0/9` acceptation (et `0/9` en
acceptation+revue), la référence genuine `2/3` (`0.666667`) et la référence
imposteur `0/3`. L'analyse des autres poids est illustrative ; seul `0,65/0,35`
fait foi. Ce scénario suppose l'indépendance des scores et **ne mesure ni le
spoofing, ni une attaque de présentation physique, ni le liveness**, absent en
V1. Il ne doit donc jamais être présenté comme une résistance au spoofing.

## 13. Comment l'API est-elle validée en cohérence, confidentialité et latence ?

`eval/api_consistency.py` s'exécute dans un processus dédié avec une base
SQLite temporaire isolée, `ENV=test`, `challenge_stub` et des clés éphémères.
`28` sondes ont été exécutées (`20` `/verify`, `8` `/identify`) : `16` réponses
`200` et `8` erreurs d'acquisition (`FACE_DECODE_ERROR: 2`, `FACE_NONE: 1`,
`FP_DECODE_ERROR: 2`, `FP_LOW_CONTRAST: 1`, `PROBE_MISSING: 2`), avec `8/8`
messages génériques mappés, `0` décision créée par échec et `0` fuite sur `28`
réponses scannées (`629` littéraux interdits testés). La cohérence API/hors
ligne est de `16/16` requêtes, écart maximal `0.000000000` (tolérance `1e-5`),
`4` paires uniques recoupées avec `scores_test.csv`, `0` écart ; les `8`
requêtes mono-modales sont cohérentes (`0` écart). Latence sur sonde mono-modale
visage contre `502` références actives dont `500` gabarits synthétiques
dupliqués explicitement non biométriques (graine `20261219`) : `/verify`
`20` mesures, médiane `0.610065 s`, p95 `0.645287 s`, max `0.650202 s`
(< `3 s` : OK) ; `/identify` `5` mesures, médiane `0.693423 s`, p95
`0.711245 s`, max `0.711906 s` (< `5 s` : OK). Le profil bimodal informatif
(`/verify` `4.130004 s`, `/identify` `5.120989 s`) est hors cible sur ce poste
à cause de l'extraction d'empreinte. Limite : mesures en processus via
`TestClient`, sans réseau, TLS, proxy ni défi cryptographique réel, et
références 1:N synthétiques sans signification biométrique.

## 14. Comment les décisions et les données biométriques sont-elles protégées ?

Les routes sensibles exigent un jeton valide, un rôle RBAC (`ADMIN`, `ENROLLER`,
`IDENTIFIER`, `AUDITOR`) et un défi-réponse ECDSA P-256 avec nonce à usage
unique et expiration. Les mots de passe sont hachés en Argon2id, les sessions
utilisent des JWT courts avec rotation du refresh token, et les gabarits
biométriques sont chiffrés en AES-256-GCM avec une DEK par gabarit, elle-même
protégée par la KEK locale. Les identifiants sont pseudonymisés par HMAC-SHA256
et les images restent en mémoire. Chaque décision enregistrée est signée en
HMAC-SHA256 avec une clé dédiée ; à la validation humaine, une signature
altérée est refusée (`409`, événement `SIGNATURE_INVALID`). Limites V1 : le mode
dégradé est désactivé par défaut, le coffre-fort de clés Vault n'est pas
déployé, et aucun mécanisme de liveness n'existe.

## 15. Quelles sont les limites principales et les conclusions interdites ?

Les limites à citer systématiquement sont : effectif TEST minuscule (`4`
échantillons valides, `2` sujets, `3` paires genuines, `3` imposteurs, `116`
exclus sur `120` tentés) ; sujets chimériques (visage LFW et empreinte FVC de
personnes différentes) qui peuvent surestimer le gain de fusion ; intervalles
de confiance non rapportés (`494/1000` tirages valides) ; identification 1:N
indisponible ; aucune métadonnée démographique donc aucune conclusion sur les
biais ou l'équité ; robustesse partielle (`10/22` conditions sans EER),
dégradations synthétiques et SOCOFing absent ; absence de liveness donc aucune
résistance au spoofing démontrée ; latence mesurée en processus avec références
synthétiques dupliquées ; zone REVIEW quasi inexistante à une ULP ; `delta`
provisoire et seuils non prêts pour la production. On ne peut donc conclure ni
à une performance générale, ni à un gain de fusion, ni à l'équité, ni à la
sécurité anti-spoofing, ni à une conformité réglementaire ou à une aptitude de
déploiement opérationnel.

## 16. Quelles sont les perspectives prioritaires pour la V2 ?

1. **Données et effectif :** collecter un jeu TEST plus large, représentatif et
   non chimérique, avec des conditions réelles d'acquisition et des métadonnées
   démographiques consenties et validées juridiquement et éthiquement.
2. **Performance et calibration :** réduire les exclusions qualité, obtenir
   assez de paires pour des intervalles de confiance robustes, calibrer
   réellement `delta` et éviter une zone REVIEW d'une seule ULP.
3. **Identification 1:N :** constituer des galeries avec au moins deux
   échantillons valides par sujet pour publier CMC, FNIR et FPIR.
4. **Sécurité et liveness :** implémenter et évaluer des mécanismes
   anti-spoofing/détection de présentation avant d'interpréter le scénario
   mono-modalité comme une résistance physique.
5. **Robustesse :** intégrer des altérations réelles ou validées, SOCOFing si
   son usage est autorisé, et des conditions dégradées réalistes.
6. **API et performance :** optimiser l'extraction d'empreinte (environ `3,9 s`)
   pour tenir les cibles de latence en profil bimodal, et mesurer hors
   `TestClient` avec réseau, TLS, défi cryptographique réel et références
   biométriques réelles.
7. **Industrialisation :** coffre-fort de clés, journal d'audit chaîné,
   supervision, tests de charge, et conservation de `summary.json` comme source
   unique de vérité reproductible.

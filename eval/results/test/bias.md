# Analyse de sous-groupes et biais — TEST gelé (T21.6)

Rapport agrégé fondé uniquement sur les métadonnées réellement présentes.

## Inventaire des métadonnées

- Colonnes du manifeste réel : `subject_id, split, face_paths, finger_paths`
- Dimensions supplémentaires du manifeste : aucune
- Fichier explicite `subject_metadata.csv` présent : `non`
- Métadonnées LFW optionnelles présentes : `non`
- Métadonnées FVC optionnelles présentes : `non`
- Sujets du manifeste : `60` (répartition : `{"dev": 30, "test": 30}`)
- Échantillons TEST valides : `4` ; sujets TEST valides : `2` ; paires genuines : `3` ; paires imposteurs : `3`

## Sous-groupes

- Dimensions détectées : aucune
- Dimensions analysées : aucune
- Analyse de sous-groupes disponible : `non`
- Motif : Aucune métadonnée démographique ou de sous-groupe réelle n'est disponible dans le manifeste ou un fichier explicite ; les noms de fichiers et chemins ne sont jamais utilisés pour inférer un attribut.

**Constat** : Aucune analyse de sous-groupes démographiques n'est réalisable avec les métadonnées réelles disponibles. L'absence de données ne permet aucune conclusion sur l'absence ou la présence de biais.

## Limites

- Le manifeste réel ne contient que subject_id, split, face_paths et finger_paths ; aucun âge, sexe, ethnicité, géographie ni condition d'acquisition n'est renseigné.
- Aucun attribut n'est déduit depuis les noms de personnes LFW, les noms de doigts FVC, les chemins, les identifiants ou les scores : ce serait une inférence non fondée.
- L'absence de métadonnées démographiques réelles n'équivaut pas à l'absence de biais ; aucune garantie d'équité n'est apportée.
- Même avec des métadonnées explicites, l'effectif TEST valide (4 échantillons, 2 sujets) serait insuffisant pour une estimation statistique de sous-groupes.

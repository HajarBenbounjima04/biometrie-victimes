# Vérifier que l'application fonctionne (démo T24)

Toutes les commandes partent de la racine du dépôt, venv actif (`source backend/.venv/bin/activate`).

## 1. Préparation (une fois)

```bash
cp .env.example .env     # puis ALLOWED_ORIGINS au format JSON : ["http://localhost:5173"]
python scripts/gen_dev_keys.py
pip install -r backend/requirements.txt -r backend/requirements-face.txt
python scripts/download_models.py
python scripts/create_admin.py admin '<mot de passe>'      # affiche le secret TOTP
```

Code TOTP à la demande : `python -c "import pyotp; print(pyotp.TOTP('<secret>').now())"`.

## 2. Contrôles automatiques

| Commande | Attendu |
|---|---|
| `cd backend && ruff check app && bandit -q -r app -ll` | aucune alerte |
| `cd backend && python -m pytest -q` | tout passe (les 5 tests « skipped » demandent `FACE_MODEL_TESTS=1`) |
| `FACE_MODEL_TESTS=1 python -m pytest -q tests/biometrics/test_face_embedder.py` | 5 passed |
| `cd frontend && npm test && npm run lint && npm run build` | tout vert |

## 3. Lancer

```bash
uvicorn app.main:app --app-dir backend --reload --reload-dir backend --port 8000   # terminal 1
cd frontend && npm install && npm run dev                                          # terminal 2 : http://localhost:5173
```

`curl -s http://127.0.0.1:8000/health` doit répondre 200 ; `/docs` liste les routes.

## 4. Parcours manuel, rôle par rôle

Pour chaque opérateur : connexion (mot de passe + TOTP), **Activer ma clé** sur le tableau de bord, puis déconnexion et reconnexion.

| Étape | Rôle | Action | Résultat attendu |
|---|---|---|---|
| 1 | ADMIN | Administration : créer `enroller` (ENROLLER), `identifier` (IDENTIFIER), `auditor` (AUDITOR) | Secret TOTP affiché **une seule fois** ; les 3 opérateurs apparaissent dans la liste |
| 2 | ENROLLER | Enrôlement : photo de visage (et empreinte) | Pseudonyme, modalité, version ; jamais de vecteur ni de nom |
| 3 | ENROLLER | Dossiers → Détails → nouvelle photo | Version 2 ; l'ancienne passe en `archived` |
| 4 | IDENTIFIER | Vérification 1:1 : pseudonyme + autre photo de la même personne | Scores, zone ACCEPT/REVIEW/REJECT, validation humaine proposée |
| 5 | IDENTIFIER | Vérification 1:1 avec la photo d'une autre personne | Zone REJECT |
| 6 | IDENTIFIER | Identification 1:N | Candidats classés, drapeau d'ambiguïté, une décision par candidat |
| 7 | IDENTIFIER | Valider ou refuser une décision | Statut mis à jour |
| 8 | ADMIN | Administration : révoquer le sujet, puis refaire l'étape 4 | Refus : le sujet n'est plus comparé |
| 9 | tout rôle | Rejouer la même requête signée (ex. `curl` avec les mêmes en-têtes de défi) | 401/409 : rejeu refusé |
| 10 | AUDITOR | Journal d'audit : liste, filtres, **Vérifier la chaîne** | `Chaîne valide (OK)` ; les étapes 1 à 8 apparaissent |

## 5. Mesure de la détection (M3)

```bash
pip install -r eval/requirements-eval.txt
export DATA_DIR=/chemin/vers/datasets
python -m eval.run_all --help
```

Les résultats (FAR, FRR, EER, ROC/DET, CMC) vont dans `eval/results/` et doivent venir **uniquement de scripts exécutés** ; seuils et poids de fusion calibrés sur le split `dev`, évalués une seule fois sur `test` (T21).

## 6. Problèmes fréquents

| Symptôme | Cause probable |
|---|---|
| 503 à l'enrôlement | modèle visage absent : `python scripts/download_models.py` |
| 401/403 sur une écriture | clé de signature non activée ou session à renouveler |
| `error parsing value for field "allowed_origins"` | `ALLOWED_ORIGINS` doit être du JSON |
| `FP_LOW_CONTRAST` sur une empreinte | image trop peu contrastée (limite connue du module empreintes) |

## Clé de signature de l'IDENTIFIER (flux en deux temps)

L'IDENTIFIER n'a pas le droit d'enregistrer sa propre clé (matrice des droits, PROJECT_CONTEXT §7). Le flux est :

1. **IDENTIFIER** : tableau de bord, **Activer ma clé**. La clé privée reste dans le navigateur (non exportable) ; la **clé publique** s'affiche. La copier.
2. **ADMIN** : page **Administration**, section « Enregistrer la clé publique d'un opérateur » : choisir l'opérateur, coller la clé, **Enregistrer la clé**.
3. **IDENTIFIER**, même navigateur : Vérification 1:1 et Identification 1:N fonctionnent.

L'AUDITOR ne signe aucune écriture : il n'a pas de clé.

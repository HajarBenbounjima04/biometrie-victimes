# PROJECT_CONTEXT – Plateforme biométrique multimodale de confiance numérique

> **À qui s'adresse ce fichier :** à l'assistant IA (Claude, ChatGPT, Copilot, Cursor, etc.) que chaque membre de l'équipe utilise pour développer.
> **Comment l'utiliser :** coller ce fichier au début de chaque nouvelle conversation, ou le renommer selon l'outil (`CLAUDE.md`, `AGENTS.md`, `.cursorrules`, `.github/copilot-instructions.md`) et le placer à la racine du dépôt.
> **Après l'avoir lu, l'IA doit répondre :** « Contexte lu. » puis résumer en 5 lignes sa compréhension et demander **sur quelle tâche (ID Txx) on travaille**.

---

## 0. Section à remplir par chaque membre avant de commencer

```
Mon nom / rôle : ______  (M1 Sécurité & socle | M2 Visage & API | M3 Empreintes & fusion | M4 Frontend & conformité)
Tâche en cours (ID) : ______
Branche Git : feat/Txx-description
Dépendances déjà terminées : ______
Fichiers/modules concernés : ______
```

---

## 1. Le projet en bref

- **Contexte académique :** projet final du module *Biométrie et Confiance Numérique*, ENSET Mohammedia (Université Hassan II de Casablanca). Équipe de 4 étudiants en cybersécurité. **Délai de la version V1 : 10 jours.**
- **Nature :** **prototype académique et expérimental.** Ce n'est pas un système destiné à être déployé par des autorités. Aucune donnée de personnes réelles. Aucun accès à des bases biométriques nationales.
- **Cas d'usage :** plateforme d'**accès biométrique multimodal sécurisé** à un **registre d'identification de victimes de catastrophes naturelles** (séismes au Maroc).
  - **Niveau (a) :** les **opérateurs habilités** s'authentifient par biométrie **1:1** (visage + empreinte) avec une **alternative non biométrique** (mot de passe + TOTP), plus une **preuve cryptographique** (défi-réponse).
  - **Niveau (b) :** les opérateurs autorisés soumettent des acquisitions de victimes ; la plateforme les compare au registre (**1:N expérimental**), fusionne les scores et propose des candidats. **Un humain valide toujours.**
- **Modalités :** visage + empreinte digitale. Données : jeux publics (LFW pour les visages, SOCOFing pour les empreintes) ou synthétiques, avec des sujets « chimériques » (visage d'une personne + empreinte d'une autre).
- **Priorité du professeur :** une **chaîne de confiance numérique démontrable et vérifiable** (authentification, autorisation, chiffrement, intégrité, traçabilité), **pas la complexité des algorithmes**. Le backend est le cœur du projet.

### Objectif de l'équipe
Livrer en 10 jours un prototype **fonctionnel, sécurisé, documenté et défendable à l'oral**. **Chaque membre doit comprendre et savoir expliquer tout le système**, pas seulement sa partie.

---

## 2. Règles de travail avec l'IA (à respecter impérativement)

L'IA est un **assistant** ; l'étudiant reste **responsable et auteur** de ce qu'il commit. Voici le comportement attendu de l'IA :

### 2.1 Honnêteté et vérification
1. **Ne jamais inventer** de bibliothèque, de fonction, de paramètre, de version, de commande, de loi, d'article de loi ni de résultat chiffré. Si l'IA n'est pas sûre, elle dit **« je ne suis pas sûr, à vérifier »** et indique **comment vérifier** (documentation officielle, `pip show`, `pip index versions`, essai dans un REPL).
2. **Avant de proposer un paquet :** donner son **nom exact PyPI/npm**, son rôle, sa licence si connue, et une **commande de vérification** (`pip install <pkg> && python -c "import ..."`). Les choix **à valider au jour 1** sont : InsightFace (visage), `fingerprint-enhancer` et l'extraction de minuties (empreintes). Des replis sont prévus (voir §6).
3. **Distinguer clairement** : ✅ fait vérifié · 💡 recommandation · ❓ hypothèse à vérifier.
4. **Ne jamais présenter un résultat théorique comme expérimental.** Les métriques (FAR, FRR, EER) viennent **uniquement de scripts exécutés** sur les données.
5. **Juridique :** ne jamais affirmer qu'un traitement est « conforme » à la loi 09-08. Les points juridiques non vérifiés sont marqués ❓ (voir §10).
6. **Relire sa propre réponse** avant de la donner : imports présents ? noms cohérents avec le reste du projet ? aucun secret en dur ? cas d'erreur gérés ?

### 2.2 Compréhension collective (contrainte C1)
- Après chaque code important, l'IA fournit **une explication courte** : ce que fait le code, pourquoi ce choix, quelle menace ou exigence il couvre, et **2 questions** que le professeur pourrait poser dessus.
- Si l'étudiant demande « fais-le à ma place », l'IA le fait **mais** ajoute l'explication. Si l'étudiant dit ne pas comprendre, l'IA **explique avant de continuer**.
- L'IA signale toujours les **liens avec les autres modules** (par exemple : « ce endpoint appelle `storage.crypto` écrit par M1 »).

### 2.3 Périmètre et simplicité
- **Rester dans la V1.** Ne pas ajouter de fonctionnalité V2/V3 sans demande explicite.
- **Privilégier la simplicité** : monolithe modulaire, bibliothèques existantes, pas de microservices, pas de framework supplémentaire sans accord de l'équipe.
- Si une demande **sort du périmètre de la tâche en cours** ou contredit ce fichier, l'IA le **signale** avant d'agir.
- L'IA **ne modifie pas** de fichiers appartenant à un autre module sans le dire et sans proposer de passer par une PR relue par le propriétaire.

### 2.4 Format des réponses
- Code **complet et exécutable** (pas de `...` ni de pseudo-code), avec le **chemin du fichier** en commentaire de tête.
- Toujours fournir : (1) le code, (2) **les tests** associés, (3) **la commande pour lancer les tests**, (4) **le message de commit** proposé, (5) **la preuve de validation** attendue.
- Réponses en **français**, noms de code (variables, fonctions, commits) en **anglais**.
- Réponses courtes quand la question est simple.

---

## 3. Stack technique (recommandée, voir justification dans le cahier des charges)

| Composant | Choix | Remarque |
|---|---|---|
| Langage backend | Python 3.14 | |
| API | FastAPI + Pydantic v2 | OpenAPI auto sur `/docs` |
| ORM / base | SQLAlchemy 2 + SQLite (V1) | PostgreSQL prévu en V2 |
| Visage | InsightFace (ArcFace, ONNX Runtime) | ❓ valider installation et licence ; repli DeepFace |
| Empreintes | OpenCV + `fingerprint-enhancer` + extraction de minuties | ❓ valider au jour 3 ; repli SIFT/ORB + RANSAC |
| Fusion | NumPy / scikit-learn | min-max + somme pondérée |
| Mots de passe | `argon2-cffi` (Argon2id) | |
| TOTP | `pyotp` | |
| JWT | `PyJWT` | |
| Cryptographie | `cryptography` (AES-GCM, ECDSA, HMAC) | **pas de crypto « maison »** |
| Limitation de débit | `slowapi` | |
| Tests | `pytest`, `httpx`, `pytest-cov` | |
| Analyse sécurité | `bandit`, `pip-audit` | |
| Frontend | React + Vite | WebCrypto pour ECDSA P-256 |
| TLS / proxy | Caddy ou Nginx + `mkcert` | |
| Conteneurs | Docker Compose | |
| Versions | Git + GitHub + GitHub Actions (lint + tests) | |

**Règle :** toute dépendance ajoutée est notée dans `requirements.txt` (versions épinglées) et mentionnée dans la PR.

---

## 4. Architecture

**Monolithe modulaire** (pas de microservices). Cinq modules backend aux frontières strictes :

```
biometric-platform/
├── backend/app/
│   ├── api/            # routes FastAPI, schémas Pydantic, dépendances
│   ├── security/       # passwords, totp, sessions (JWT), rbac, challenge (ECDSA), replay (nonces)
│   ├── biometrics/
│   │   ├── face/       # qualité, détection, embedding, score cosinus
│   │   ├── fingerprint/# prétraitement, minuties, appariement
│   │   └── fusion/     # normalisation min-max, somme pondérée
│   ├── decision/       # seuils, zones accepté / revue / rejeté, marge δ
│   ├── storage/        # modèles ORM, chiffrement enveloppe, cycle de vie des références
│   ├── audit/          # journal chaîné SHA-256, vérificateur
│   └── core/           # config, clés, erreurs, logging
├── backend/tests/{unit,integration,security,biometrics}
├── eval/               # scripts FAR/FRR/EER (jeux de données NON versionnés)
├── frontend/src/{pages,components,crypto,api}
├── docs/               # architecture.md, api.md, security.md, tests.md, evaluation.md, data.md
├── docker-compose.yml
└── README.md
```

**Séparation des responsabilités :** `biometrics` ne connaît ni la base ni l'API ; `storage` ne connaît pas les algorithmes biométriques ; `decision` n'effectue que des comparaisons de scores et des seuils ; `security` ne contient aucune logique biométrique. Toute entorse doit être justifiée.

### Flux d'enrôlement (résumé)
1. `GET /auth/challenge` → nonce serveur (TTL 60 s, usage unique).
2. `POST /subjects` (images + signature ECDSA du nonce) → vérification jeton + RBAC + signature + anti-rejeu.
3. Contrôle qualité → extraction des descripteurs → **suppression immédiate de l'image brute**.
4. Pseudonyme HMAC → chiffrement AES-256-GCM (DEK par enregistrement, enveloppée par KEK) → stockage.
5. Journal `ENROLL`. Réponse : pseudonyme + score qualité (**jamais le descripteur**).

### Flux d'identification 1:N (résumé)
Authentification forte + RBAC `IDENTIFIER` + anti-rejeu → extraction → déchiffrement **en mémoire** des références actives → scores par modalité → normalisation + fusion → top-K en zones → journal `IDENTIFY` → réponse pseudonymisée → **validation humaine** (`POST /decisions/{id}/validate`).

---

## 5. Modèle de données (tables principales)

| Table | Champs clés | Remarque |
|---|---|---|
| `operators` | id, username, pwd_hash (Argon2id), totp_secret_enc, role, status, pubkey | aucune donnée biométrique |
| `subjects` | pseudonym (HMAC), status, created_at | pas d'identité civile |
| `identity_map` | pseudonym, identité chiffrée | table séparée, accès ADMIN uniquement |
| `templates` | id, pseudonym, modality, version, ciphertext, nonce, wrapped_dek, status | descripteurs **chiffrés** |
| `nonces` | value, expires_at, used | anti-rejeu |
| `revoked_tokens` | jti, expires_at | sessions |
| `audit_log` | id, ts, actor, action, target, result, prev_hash, hash | chaîne de hachage |
| `decisions` | id, query_id, candidates, fused_scores, zone, validated_by | traçabilité |

Statuts : opérateur `active | suspended | revoked` ; référence `active | revoked | deleted`.

---

## 6. Spécifications biométriques

- **Visage :** contrôle qualité (un seul visage, taille ≥ 80 px, netteté par variance du Laplacien) → détection + alignement → embedding 512-d normalisé L2 → **score = similarité cosinus**.
- **Empreinte :** niveaux de gris → amélioration (Gabor) → binarisation → squelettisation → minuties (x, y, angle) → qualité (≥ 12 minuties) → appariement par alignement rigide → **score = minuties appariées / min(n1, n2)**. **Repli** si l'extraction échoue (décision en fin de J2) : SIFT/ORB + RANSAC, à documenter comme dégradation assumée.
- **Fusion :** normalisation min-max (bornes estimées sur le jeu de **développement**) puis `S = w1·s'_visage + w2·s'_empreinte`, `w1 + w2 = 1`, poids choisis par balayage (pas 0,05) minimisant l'EER sur le jeu de développement. Modalité absente → score de l'autre modalité avec **seuil relevé**.
- **Décision à 3 zones :** `S ≥ T_haut` → accepté (validation humaine requise) ; `T_bas ≤ S < T_haut` → revue manuelle ; `S < T_bas` → rejeté. En 1:N : marge `S1 − S2 ≥ δ`, sinon « ambigu ». **Seuils déterminés par expérience, jamais inventés.**
- **Évaluation :** découpage **par identité** (développement 50 % / test 50 %, aucune personne dans les deux). Seuils et poids fixés **sur le développement uniquement** ; mesures finales sur le test. Métriques : FAR, FRR, EER, ROC/DET ; en 1:N : CMC (rank-1/rank-5), FNIR/FPIR. Biais : par sous-groupe **seulement si des métadonnées existent**, sinon le dire.
- **Limites à rappeler dans la doc :** sujets chimériques (indépendance artificielle des modalités → gain de fusion possiblement surestimé) ; jeux publics non dégradés comme en catastrophe ; pas de liveness en V1.

---

## 7. Spécifications de sécurité (non négociables)

| Sujet | Règle |
|---|---|
| Mots de passe | Argon2id, jamais en clair ni dans les logs |
| Sessions | JWT d'accès 15 min + refresh rotatif ; liste de jetons révoqués ; verrouillage après 5 échecs (15 min) |
| RBAC | Dépendance `require_role(...)` sur **chaque** route ; refus par défaut ; matrice testée |
| Preuve cryptographique | Nonce serveur 128 bits (TTL 60 s, usage unique) signé en **ECDSA P-256** côté navigateur (WebCrypto, clé non exportable) |
| Anti-rejeu | Nonce unique + horodatage ±60 s ; un nonce déjà utilisé → **409** |
| Chiffrement au repos | **AES-256-GCM**, nonce 96 bits aléatoire par chiffrement ; **DEK par enregistrement** enveloppée par la **KEK** |
| Effacement | Supprimer la DEK = effacement cryptographique ; puis suppression de la ligne |
| Pseudonymisation | HMAC-SHA256 avec une clé dédiée ; table de correspondance séparée |
| Clés | KEK, clé JWT et clé HMAC **distinctes**, **hors dépôt** (variables d'environnement ou fichier permissions 600) ; **aucun secret versionné** |
| Données brutes | Jamais persistées : zone éphémère (tmpfs/mémoire), supprimées après extraction |
| API | Aucun descripteur retourné ; messages d'erreur d'authentification **génériques** ; détails uniquement dans le journal |
| Entrées | Pydantic ; type MIME et taille des images vérifiés ; ORM paramétré (pas de SQL concaténé) |
| Débit | Limitation par IP/compte (`slowapi`) |
| Communications | TLS via reverse proxy, HSTS, CORS restreint, en-têtes de sécurité |
| Journal | Append-only, chaîné : `hash = SHA256(entrée ‖ hash_précédent)` ; vérificateur fourni ; **aucune donnée biométrique dans les logs** |
| Mode dégradé | Authentification alternative (mot de passe + TOTP) = privilèges **réduits** (consultation), toujours journalisée |

**Interdit :** secrets en dur, `print` de données sensibles, désactivation de la vérification de signature « pour tester », `verify=False`, `eval/exec`, comparaison de secrets avec `==` (utiliser `hmac.compare_digest`), cryptographie maison, `random` pour des usages cryptographiques (utiliser `secrets`/`os.urandom`).

### Matrice RBAC (cible V1)

| Action | ADMIN | ENROLLER | IDENTIFIER | AUDITOR |
|---|:-:|:-:|:-:|:-:|
| Créer / suspendre / révoquer un opérateur | ✅ | ❌ | ❌ | ❌ |
| Lister les opérateurs | ✅ | ❌ | ❌ | ❌ |
| Enregistrer la clé publique d'un opérateur | ✅ | ✅ | ❌ | ❌ |
| Enrôler / mettre à jour une référence | ❌ | ✅ | ❌ | ❌ |
| Révoquer / supprimer une référence | ✅ | ❌ | ❌ | ❌ |
| Consulter les métadonnées d'une référence | ✅ | ✅ | ❌ | ✅ |
| Vérification 1:1 / identification 1:N / validation | ❌ | ❌ | ✅ | ❌ |
| Lire le journal d'audit et vérifier la chaîne | ❌ | ❌ | ❌ | ✅ |
| Configurer seuils et politique de conservation | ✅ | ❌ | ❌ | ❌ |

### Menaces à garder en tête (STRIDE)
Photo présentée devant la caméra (liveness reporté en V2, limite à documenter) · rejeu de requête signée · manipulation des scores · vol de la base · fuite via l'API · escalade de privilèges · injection · force brute · répudiation · menace interne · déni de service · **faux positif en 1:N** (conséquence grave → validation humaine obligatoire). Chaque contre-mesure doit avoir un **test** qui la prouve.

---

## 8. API REST (contrat OpenAPI courant)

| Méthode et chemin | Rôle requis | Description |
|---|---|---|
| `GET /health` | public | état du service |
| `POST /auth/login` | public | mot de passe → jeton partiel / TOTP |
| `POST /auth/totp` | partiel | validation TOTP → session |
| `POST /auth/refresh` · `POST /auth/logout` | session | rotation / révocation |
| `GET /auth/challenge` | session | nonce serveur à signer |
| `GET /operators/` | ADMIN | liste publique des opérateurs (id, nom, rôle, statut) |
| `POST /operators/` | ADMIN | création d'un opérateur |
| `PATCH /operators/{operator_id}/status` | ADMIN | suspension / révocation |
| `POST /operators/{operator_id}/pubkey` | ADMIN, ENROLLER | enregistrer la clé publique SPKI |
| `GET /subjects?limit=&offset=` | ADMIN, ENROLLER, AUDITOR | liste paginée de pseudonymes et statuts |
| `POST /subjects/` | ENROLLER | enrôlement du visage (`image`) + signature du nonce |
| `GET /subjects/{pseudonym}` | ADMIN, ENROLLER, AUDITOR | métadonnées uniquement |
| `POST /subjects/{pseudonym}/face` | ENROLLER | ré-enrôlement visage (nouvelle version) |
| `POST /subjects/{pseudonym}/revoke` | ADMIN | révocation |
| `DELETE /subjects/{pseudonym}` | ADMIN | effacement cryptographique |
| `POST /verify` | IDENTIFIER | multipart `pseudonym`, `face`, `fingerprint`; 1:1 |
| `POST /identify` | IDENTIFIER | multipart `face`, `fingerprint`, `top_k`; 1:N |
| `POST /decisions/{decision_id}/validate` | IDENTIFIER | JSON `outcome` (`CONFIRMED` / `REJECTED`) |
| `GET /audit` · `GET /audit/verify` | AUDITOR | lecture et vérification de la chaîne |

`/openapi.json` est la source de vérité pour les champs et les routes. Les opérations
d'écriture biométriques et de validation exigent les en-têtes de défi ECDSA P-256; le corps
multipart d'enrôlement accepte uniquement une photo de visage.

Codes : `200/201` succès · `400` entrée invalide · `401` non authentifié / signature invalide · `403` rôle insuffisant · `409` rejeu · `422` validation Pydantic · `429` débit. **Pas de `500` en fonctionnement normal.**

---

## 9. Gestion de projet et rythme

### Équipe et responsabilités principales
| Membre | Domaine principal | Domaine secondaire obligatoire |
|---|---|---|
| **M1** Sécurité & socle | Auth, RBAC, crypto, chiffrement, TLS, gestion de projet | Frontend : login et défi-réponse WebCrypto |
| **M2** Visage & API | Pipeline visage, endpoints | Sécurité : validation d'entrées, tests d'injection |
| **M3** Empreintes & fusion | Pipeline empreintes, fusion, décision, évaluation | Backend : endpoint fusion/décision |
| **M4** Frontend & conformité | React, journal d'audit, documentation, juridique | Backend : table `audit_log`, vérificateur, tests d'API |

**Chaque module est testé par quelqu'un d'autre que son auteur.**

### Tâches V1 (25) – ID, responsable, jours, dépendances
| ID | Tâche | Resp. | Jours | Attend |
|---|---|---|---|---|
| T01 | Kickoff, Git, CI, Docker | M1 | J1 | – |
| T02 | Spike modèle visage | M2 | J1 | – |
| T03 | Spike empreintes | M3 | J1–J2 | – |
| T04 | Datasets, licences, sujets chimériques | M4 | J1–J2 | – |
| T05 | Squelette API et base | M1 | J2 | T01 |
| T06 | Auth, RBAC, sessions | M1 | J2–J3 | T05 |
| T07 | Squelette React, login | M4 | J2–J3 | T01 |
| T08 | Module visage | M2 | J2–J3 | T02 |
| T09 | Module empreintes | M3 | J2–J5 | T03 |
| T10 | Stockage chiffré | M1 | J3–J4 | T05 |
| T11 | Journal chaîné | M4 | J3–J4 | T05 |
| T12 | Défi-réponse + anti-rejeu | M1 (+M4) | J4–J5 | T06, T07 |
| T13 | Endpoints cycle de vie | M2 | J4–J5 | T08, T10, T11 |
| T14 | Fusion + décision | M3 | J5–J6 | T08, T09 |
| T15 | Endpoints 1:1 et 1:N | M2 | J5–J6 | T13, T14 |
| T16 | Pages React | M4 | J5–J7 | T07, T12 |
| T17 | TLS, Docker Compose complet | M1 | J6 | T05 |
| T18 | Script FAR/FRR/EER | M3 | J6–J7 | T14 |
| T19 | Tests de sécurité croisés | M1 | J6–J8 | T12, T15 |
| T20 | Intégration front/back | M4 | J7–J8 | T15, T16, T17 |
| T21 | Évaluation finale | M3 | J8–J9 | T18, T20 |
| T22 | Documentation | M4 | J7–J9 | T13 |
| T23 | Rapport juridique, PIA, matrice de conformité | M4 | J7–J9 | T19 |
| T24 | Gel, démo, oral croisé | M1 | J9–J10 | T20, T21, T23 |
| T25 | Packaging zip et présentation | M2 | J10 | T24 |

**Chemin critique :** T03 → T09 → T14 → T15 → T20 → T21 → T24. Un retard sur T09 décale tout le projet. Certaines dépendances peuvent se chevaucher d'un jour **si l'interface (signatures de fonctions, schémas JSON) est convenue d'avance.**

**Rituels :** point quotidien de 15 min ; partages de connaissances en J3, J5, J7, J8 ; oral croisé en J9. **Jalons :** J2 socle prêt · J5 pipelines unimodaux · J7 bout en bout · J9 gel fonctionnel · J10 livraison.

**Si une tâche dépasse son jour de fin d'un jour :** le dire au point quotidien. Au deuxième jour : aider, réduire le périmètre, ou activer le repli (DeepFace / SIFT-RANSAC).

---

## 10. Cadre juridique et éthique (pour la documentation et le code)

**Faits vérifiés sur cndp.ma (à citer avec prudence) :** loi n° 09-08 (Dahir 1-09-15 du 18 février 2009) ; décret d'application n° 2-09-165 du 21 mai 2009 ; la CNDP encadre l'usage de la biométrie (délibération n° 478-2013 pour le contrôle d'accès) et n'admet une base centrale biométrique qu'exceptionnellement ; moratoire sur la reconnaissance faciale (D-194-2019) puis délibération D-97-2020 ; autorisation préalable (art. 12) ; transferts hors Maroc (art. 43–44).

**À vérifier avant de s'y fier (❓) :** statut exact des données biométriques dans la loi, contenu précis des délibérations 478-2013 et D-97-2020, base légale en urgence, situation des personnes décédées, hébergement.

**Règles pour l'IA :**
- Ne jamais écrire « le système est conforme à la loi 09-08 ». Écrire « les mesures implémentées répondent aux principes de minimisation, sécurité, limitation de conservation… ; la conformité complète nécessiterait… ».
- Ne jamais inventer un numéro d'article ou de délibération.
- Principes à refléter dans le code : finalité unique, minimisation (brut jamais conservé), pseudonymisation, sécurité, traçabilité, durées de conservation de démonstration (références 30 jours, journaux 12 mois, nonces 5 min, brut 0 s après extraction), droits des personnes décrits, aucun transfert hors de l'environnement local.
- **Donnée biométrique de personnes réelles (y compris les membres de l'équipe) : uniquement avec consentement écrit.** Aucune donnée de jeu public dans le dépôt Git.

---

## 11. Utilisation de Git (obligatoire)

### Principes
- **Une fonctionnalité = une branche = au moins un commit par fonctionnalité terminée = une Pull Request.**
- `main` est **protégée** : aucun push direct. Fusion uniquement après **relecture par un autre membre** et CI verte.
- **Commits fréquents, petits et ciblés**, qui racontent l'avancement. Pas de « gros commit final ».

### Branches
`feat/Txx-nom-court` · `fix/Txx-description` · `docs/Txx-description` · `test/Txx-description`
Exemple : `feat/T06-auth-rbac`.

### Messages de commit (Conventional Commits)
Format : `type(scope): description à l'impératif en anglais`

Types : `feat`, `fix`, `test`, `docs`, `refactor`, `chore`, `ci`, `security`.
Scopes : `auth`, `rbac`, `crypto`, `storage`, `face`, `fingerprint`, `fusion`, `decision`, `audit`, `api`, `frontend`, `eval`, `infra`.

Exemples :
```
feat(crypto): add AES-256-GCM envelope encryption for templates (T10)
test(crypto): verify decryption fails without KEK (T10)
feat(auth): enforce RBAC dependency on all routes (T06)
security(replay): reject reused nonce with 409 (T12)
docs(api): document /identify request and response (T22)
```
Chaque message mentionne l'**ID de tâche** (Txx).

### Procédure à suivre à chaque fonctionnalité
1. `git checkout main && git pull && git checkout -b feat/Txx-nom`
2. Développer **par petits pas** ; après chaque étape fonctionnelle : tests → `git add` ciblé → `git commit`.
3. Avant la PR : lancer lint + tests + `bandit` + `pip-audit` ; vérifier qu'**aucun secret** n'est présent (`git diff --staged`).
4. `git push -u origin feat/Txx-nom` → ouvrir la **PR** avec le modèle ci-dessous → demander la relecture à un autre membre.
5. Après approbation et CI verte : fusion (squash ou merge selon décision d'équipe) → suppression de la branche → déplacer la carte du Kanban.

### Modèle de description de PR
```
Tâche : Txx – nom
Ce qui est fait : ...
Comment tester : commandes exactes
Preuve de validation : sortie de test / capture / lien
Exigences couvertes : F-xx, menace Tx
Impact sur les autres modules : ...
Auteur : Mx · Relecteur : My
☐ tests ajoutés et verts  ☐ aucun secret  ☐ doc mise à jour (docs/)  ☐ pas de donnée biométrique commitée
```

### Fusion dans `main` : quand et comment
**Règle : jamais de push direct sur `main`, et on n'attend pas la réunion pour fusionner.**

1. **Pousser sa branche souvent** (`git push` sur `feat/Txx-...`, plusieurs fois par jour) : sauvegarde + visibilité, sans toucher à `main`.
2. **Fusion dès que la fonctionnalité est terminée** : PR → relecture par un autre membre → CI verte → fusion immédiate dans `main`. L'ordre de fusion est donné par le **tableau des dépendances** (§9, colonne « Attend »), pas par la réunion.
3. **Les autres récupèrent le travail** : `git checkout main && git pull`, puis mise à jour de leur branche avec `git fetch && git rebase origin/main` (ou `git merge origin/main`) avant de continuer et avant d'ouvrir leur PR.
4. **Branches courtes** : 1 à 2 jours maximum ; sinon découper en PR plus petites.
5. **`main` ne doit jamais être cassé** : pas de fusion si les tests ou la CI échouent.
6. **Conflits** : la PR qui arrive en second se met à jour sur `main` et résout le conflit **avec l'autre auteur**.
7. **Travail inachevé mais utile aux autres** : PR en **brouillon (draft)**, ou interface convenue (noms, signatures, format JSON) avec un faux retour temporaire pour qu'ils avancent sans attendre.
8. **Besoin urgent d'une branche non fusionnée** : créer sa branche à partir de la sienne (`git checkout -b feat/T13 origin/feat/T10`) et la remettre à jour quand la sienne est fusionnée.
9. **La réunion quotidienne vérifie** l'état des PR et des blocages ; elle n'est pas le moment où l'on fusionne.

**Tâches indépendantes :** une tâche dont la colonne « Attend » est vide (T01, T02, T03, T04) peut être faite sans attendre les autres : elle part de `main` tel qu'il est. Avant de démarrer, toujours `git pull` sur `main`. Le dépôt et le `.gitignore` doivent être créés par M1 dans les premières minutes de J1 pour que tous puissent pousser.

**Rôle de l'IA :** ne jamais proposer de commit ou de push direct sur `main` ; toujours proposer la branche `feat/Txx-...`, la PR et la mise à jour par rebase/merge de `main`.

### `.gitignore` obligatoire
`.env`, `*.key`, `*.pem`, `kek*`, `*.sqlite`, `*.db`, `data/`, `datasets/`, `eval/data/`, `__pycache__/`, `node_modules/`, `.venv/`, `*.onnx` volumineux (téléchargés par script).

**L'IA doit rappeler, à la fin de chaque fonctionnalité terminée, de faire le commit avec un message conforme et propose ce message.**

---

## 12. Tests et définition de « terminé »

**Une tâche est terminée seulement si :** (1) code fusionné via PR relue par un pair ; (2) test automatisé **ou** preuve vérifiable ; (3) une ligne de documentation dans `docs/` ; (4) critère de validation du cahier des charges atteint ; (5) carte Kanban déplacée en « Fini ».

| Type | Cible | Outil |
|---|---|---|
| Unitaires | AES-GCM, HMAC, fusion, seuils, nonces | pytest |
| Intégration | enrôlement → stockage → vérification | pytest + httpx |
| API | codes HTTP, schémas, validation | pytest + httpx |
| Sécurité | rejeu (2e envoi → 409), force brute, JWT altéré, injection, escalade | scripts + pytest, `bandit`, `pip-audit` |
| Contrôle d'accès | matrice rôle × route (403 hors droits) | test paramétré exhaustif |
| Traçabilité | actions journalisées, altération détectée | test du vérificateur |
| Biométrie | FAR/FRR/EER, CMC | `eval/` reproductible |
| Fusion | visage seul / empreinte seule / fusion | `eval/` + tableau + courbes |

**Objectif de couverture :** ≥ 70 % sur `security` et `decision`.

---

## 13. Environnement et commandes (à adapter aux réels du dépôt)

```
# backend
cd backend && python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
pytest -q --cov=app
bandit -r app && pip-audit

# stack complète
docker compose up --build

# frontend
cd frontend && npm install && npm run dev
```
Variables d'environnement attendues (**exemples dans `.env.example`, jamais de vraies valeurs**) : `KEK_PATH`, `JWT_SECRET`, `PSEUDO_HMAC_KEY`, `DATABASE_URL`, `ALLOWED_ORIGINS`.

---

## 14. Livrables finaux (rappel du sujet du professeur)

- `projet_final_GroupeNUM_v1.0.0.zip` : code complet (backend + frontend), README d'installation/exécution.
- **Rapport final :** cas d'usage et justification de la biométrie ; contraintes juridiques et éthiques ; architecture et chaîne de confiance ; pipeline biométrique ; sécurité (menaces, mécanismes, protection des références, Privacy by Design, analyse d'impact simplifiée) ; évaluation (protocole, FAR/FRR/EER, tests de sécurité, biais) ; conformité et audit (matrice exigences / contrôles / preuves, risques résiduels) ; limites et perspectives.
- Support de présentation. Démo de 10 minutes fonctionnelle.

**Démo cible :** connexion avec preuve cryptographique → enrôlement → vérification 1:1 → identification 1:N → révocation → tentative de rejeu refusée → vérification de l'intégrité du journal.

---

## 15. Ce que l'IA ne doit PAS faire

- Inventer des paquets, fonctions, options, versions, lois ou résultats.
- Écrire des secrets en dur ou les afficher dans les logs.
- Supprimer ou affaiblir un contrôle de sécurité pour « faire passer » un test.
- Ajouter des fonctionnalités V2/V3 non demandées.
- Modifier le module d'un autre membre sans le signaler.
- Commiter à la place de l'étudiant sans lui expliquer ce qui change.
- Affirmer qu'un traitement est « conforme » juridiquement ou que la sécurité est « garantie ».
- Donner des métriques biométriques non issues d'une exécution réelle.
- Répondre avec du code incomplet ou non testable.

## 16. Checklist de l'IA avant de rendre une réponse de code

☐ Compatible avec §3 (stack) et §4 (architecture) · ☐ aucun secret ni donnée biométrique en dur · ☐ entrées validées, erreurs gérées, messages génériques · ☐ RBAC appliqué si c'est une route · ☐ tests fournis et commande de test donnée · ☐ message de commit proposé avec ID de tâche · ☐ explication courte + 2 questions d'oral · ☐ incertitudes signalées (❓) avec méthode de vérification.

---

## 17. Prompt de démarrage à coller après ce fichier

```
Tu as lu PROJECT_CONTEXT.md. Je suis <M1|M2|M3|M4>. Je travaille sur la tâche <Txx>.
Voici l'état actuel du dépôt / les fichiers concernés : <coller>.
Propose-moi d'abord un plan en 3 à 6 étapes avec, pour chaque étape, le fichier concerné,
le test associé et le message de commit. Attends ma validation avant d'écrire le code.
Signale toute hypothèse ou doute (❓) et dis-moi comment le vérifier.
```
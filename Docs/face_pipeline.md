# Pipeline visage (T08) - interface et paramètres

**Module** : `backend/app/biometrics/face/` - responsable M2. Ne dépend ni de la base ni de l'API.

## Pipeline
image JPEG/PNG (mémoire) -> `decode_image` (signature, taille <= 5 Mo, côtés 32..4096 px) -> détection InsightFace `buffalo_l`
-> rejet si 0 ou plusieurs visages -> `assess_quality` (visage >= 80 px, netteté = variance du Laplacien >= seuil)
-> embedding ArcFace 512-d normalisé L2 -> `cosine_score` (similarité cosinus dans [-1, 1]).

## Interface utilisée par les autres modules
| Fonction | Rôle | Utilisée par |
|---|---|---|
| `get_embedder().extract(image_bytes) -> FaceDescriptor` | extraction (`.embedding`, `.quality.score`) | T13 enrôlement, T15 vérification/identification |
| `cosine_score(a, b) -> float` | score visage brut | T14 fusion |
| `embedding_to_bytes(e)` / `embedding_from_bytes(b)` | 2048 octets float32 à chiffrer / après déchiffrement | T10 stockage |
| `FaceError(code, detail)` | `code`/`detail` pour le journal, `public_message` pour le client | T13, T15, T11 |

Codes d'erreur : `NO_FACE`, `MULTIPLE_FACES`, `FACE_TOO_SMALL`, `IMAGE_BLURRY`, `INVALID_IMAGE`, `MODEL_UNAVAILABLE`, `INVALID_EMBEDDING`.

## Paramètres (à valider, jamais présentés comme résultats)
- `MIN_FACE_PX = 80` : fixé par le cahier des charges (IV.2).
- `BLUR_THRESHOLD = 50.0` : valeur de départ, ❓ à calibrer sur le jeu de développement (T18) ; la netteté est mesurée sur le visage redimensionné à 112 x 112.
- Les seuils de décision (T_haut, T_bas) ne sont pas dans ce module : ils relèvent de `decision` (T14).

## Tests
    cd backend && pytest -q                                   # CI légère (sans modèle)
    pip install -r requirements-face.txt
    FACE_MODEL_TESTS=1 pytest tests/biometrics/test_face_embedder.py -q   # avec le vrai modèle

## Limites
- Les tests avec modèle simulent « même personne » par des variantes de la même photo ; la mesure genuine/impostor
  sur des personnes différentes se fait avec LFW (spike T02, puis T18/T21).
- Pas de liveness en V1 (menace T1 documentée). Poids InsightFace : licence recherche ❓ à vérifier.
- Le détecteur et l'embedding tournent sur CPU ; les temps de traitement sont donnés dans `Docs/T02_spike_face.md`.

## Contrat avec l'API (PLAN_M2 §2)

Interface publique : `app.biometrics.face.service` (ré-exportée par `app.biometrics.face`).

| Fonction | Rôle |
|---|---|
| `extract_template(image_bytes)` | image JPEG/PNG → `FaceTemplate(version, embedding)` |
| `extract_embedding_array(image_bytes)` | image → vecteur 512-d normalisé |
| `serialize_template` / `deserialize_template` | 2049 octets (version + 512 float32), validation stricte, sans pickle |
| `compare(a, b)` / `compare_many(probe, gallery)` | cosinus 1:1 / 1:N, dans [-1, 1] |

Erreurs (`app.biometrics.errors`) :

- `AcquisitionError(code)` → HTTP 422 `{"error":"acquisition_failed","code":...}` ; le texte lisible vient d'une
  table côté API. Codes : `FACE_DECODE_ERROR`, `FACE_TOO_LARGE`, `FACE_TOO_SMALL`, `FACE_NONE`,
  `FACE_MULTIPLE`, `FACE_BLURRY`, `FACE_LOW_CONFIDENCE`.
- `ModelUnavailableError` → HTTP 503 générique ; `TemplateError` → HTTP 500 générique + journal.
- `AcquisitionError.message` est un détail technique pour le journal : ne jamais le renvoyer au client.

Seuils de départ à calibrer sur les données réelles : `BLUR_THRESHOLD=50`, `MIN_DET_SCORE=0.5`, `MIN_FACE_PX=80`.

# Visage : API InsightFace réellement installée (T02)

Relevé par `01_inspect_api.py` (ne pas coder de mémoire : l'API change selon les versions).

## Environnement

- `insightface` 2.1, `onnxruntime` 1.32.0 (CPU), `opencv-python-headless` 5.1.0.95, `numpy` 2.4.6.
- Modèle : pack `buffalo_l` (SCRFD `det_10g.onnx` pour la détection, ArcFace `w600k_r50.onnx` pour la reconnaissance).
- Poids : environ 275 Mo dans `~/.insightface/models/buffalo_l`, jamais dans Git. Licence : usage recherche, à vérifier avant tout autre usage.
- Téléchargement et vérification SHA-256 : `python scripts/download_models.py`.

## Signatures relevées

```python
FaceAnalysis.__init__(self, name='buffalo_l', root='~/.insightface', allowed_modules=None, *,
                      addons=None, liveness_mode='normal', liveness_threshold=0.8, **kwargs)
FaceAnalysis.prepare(self, ctx_id=0, det_thresh=0.5, det_size=None)
FaceAnalysis.get(self, img, max_num=0, det_metric='default')
SCRFD.detect(self, img, input_size=None, max_num=0, metric='default', det_thresh=None)
ArcFaceONNX.get(self, img, face)
```

## Comportement utile à retenir

- `FaceAnalysis.get(img)` détecte (`det_model.detect` -> boîtes `[n, 5]` et points clés), construit des `Face`
  puis appelle le modèle de reconnaissance, qui renseigne `face.embedding` (alignement `face_align.norm_crop`).
- L'embedding fait 512 valeurs `float32` ; il est normalisé L2 par le backend (`score.normalize_embedding`)
  avant tout calcul de cosinus.
- `allowed_modules=['detection', 'recognition']` évite de charger les modèles inutiles (points 3D/2D, genre-âge).
- `ctx_id=-1` force le CPU ; `det_size=(640, 640)` est la valeur de départ du backend.
- Le premier chargement coûte environ 1 s ; il est fait une seule fois par processus (`FaceEmbedder`, thread-safe).

## Décisions qui en découlent

- InsightFace est retenu (spike : 10/10 embeddings, voir `docs/T02_spike_face.md`). Repli DeepFace non déclenché.
- Les images LFW avec plusieurs visages sont refusées par le backend (`FACE_MULTIPLE`) ; la politique d'évaluation
  (T18/T21) reste à fixer avec M3.
- Seuils de qualité (`MIN_FACE_PX=80`, `BLUR_THRESHOLD=50`, `MIN_DET_SCORE=0.5`) : valeurs de départ à calibrer sur le jeu de développement.

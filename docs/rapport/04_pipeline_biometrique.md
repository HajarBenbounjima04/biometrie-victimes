# 4. Pipeline biométrique multimodal

> **Sources internes :** [`docs/face_pipeline.md`](../face_pipeline.md), [`docs/T02_spike_face.md`](../T02_spike_face.md), [`docs/fingerprint.md`](../fingerprint.md), [`docs/fingerprint-spike.md`](../fingerprint-spike.md), [`docs/fusion.md`](../fusion.md), [`docs/decisions.md`](../decisions.md) et [`docs/eval_freeze.md`](../eval_freeze.md).

---

## 4.1 Acquisition et validation d'entrées

Toutes les images sont traitées **exclusivement en mémoire** (`5 Mo` maximum par fichier, lecture bornée par blocs de 64 Ko dans `backend/app/api/validation.py`) et ne sont jamais écrites en base ni sur disque. Le type MIME déclaré par le client n'est pas utilisé comme preuve : la signature binaire réelle est vérifiée par le décodeur d'image.

Les champs multipart canoniques sont `face` et `fingerprint` (avec alias `image` et `finger` acceptés). En cas de défaut d'acquisition, l'API retourne `HTTP 422` (`{"error": "acquisition_failed", "code": "...", "message": "..."}`) avec un message français générique ; le détail technique est consigné uniquement dans le journal serveur.

## 4.2 Modalité visage (`backend/app/biometrics/face/`)

- **Modèle retenu (décision T02/T08) :** InsightFace `buffalo_l` (détection SCRFD + embedding **ArcFace 512-d normalisé L2** via ONNX Runtime CPU). Les poids utilisés (`det_10g.onnx`, `w600k_r50.onnx`) sont vérifiés par empreinte SHA-256 épinglée dans `scripts/download_models.py` (non versionnés dans Git).
- **Contrôle qualité :**
  - rejet si `0` ou `> 1` visage détecté (`FACE_NONE`, `FACE_MULTIPLE`),
  - taille minimale `MIN_FACE_PX = 80` px (`FACE_TOO_SMALL`),
  - score détecteur minimal `MIN_DET_SCORE = 0.5` (`FACE_LOW_CONFIDENCE`),
  - netteté mesurée par la variance du Laplacien sur visage `112 × 112` (`BLUR_THRESHOLD = 50.0`, `FACE_BLURRY`).
- **Comparaison :** similarité cosinus dans `[-1, 1]`.
- **Sérialisation :** format binaire strict sans `pickle` (`2049` octets : version + 512 `float32`).
- **Validation initiale T02 :** `10/10` embeddings 512-d produits sur un échantillon LFW (CPU, ~234–381 ms/image ; chargement modèle ~1,1 s).

## 4.3 Modalité empreinte digitale (`backend/app/biometrics/fingerprint/`)

- **Choix algorithmique (décision T03 du 2026-12-05) :** après réévaluation exploratoire sur 20 paires genuines + 20 paires imposteurs du split `dev` :
  - le prototype minuties (`fingerprint-enhancer` / `fingerprint-feature-extractor`) atteignait `112/120` images avec ≥ 12 minuties mais une séparation faible (`AUC = 0.6250`, moyennes `0.2211` / `0.1868`) ;
  - le repli **SIFT + RANSAC** (ratio de Lowe `0.75`, `cv2.estimateAffinePartial2D` + `cv2.RANSAC`) obtenait une séparation nettement supérieure (`AUC = 0.9825`, moyennes `0.0524` / `0.0021`).
  - **Décision :** conservation de l'option B (**SIFT + RANSAC**) pour la V1.
- **Contrôle qualité & format :** entrée `BMP`/`JPEG`/`PNG`/`TIFF` (support TIFF ajouté en T18/T21 pour FVC Set B), contrôle de contraste global, de cohérence d'orientation et de surface utile.
- **Limite majeure observée (T09.10 et T21) :** le filtre `FP_LOW_CONTRAST` rejette massivement les empreintes FVC Set B (`102/120` sur `dev` lors de T09.10 ; `114/120` sur `test` lors de T21). De plus, le temps moyen d'extraction mesuré en T09.10 était d'environ `3,97 s` par empreinte acceptée (contre `< 1 ms` pour l'appariement), ce qui pèse sur la latence bimodale.

## 4.4 Fusion au niveau des scores (`backend/app/biometrics/fusion/`)

Le module de fusion ne manipule que des scores numériques (aucune image ni gabarit) :

1. **Normalisation min-max bornée sur `[0, 1]`** (bornes estimées sur `dev` uniquement, puis gelées en T21.1) :
   $$s'_m = \operatorname{clip}\left(\frac{s_m - \min_m}{\max_m - \min_m}, 0, 1\right)$$
   - Bornes figées (`backend/config/fusion.json`, version `dev-tuned-2026-12-18`, SHA-256 `5db7075ac6189c198943b446b40d641523f1b37ffcc9fe1f8081da6b5470de65`) :
     - visage : `[-0.12879714531549702, 0.780049906986455]`
     - empreinte : `[0.0, 0.05]`
2. **Somme pondérée :**
   $$S = w_{\text{face}} \cdot s'_{\text{face}} + w_{\text{fp}} \cdot s'_{\text{fp}}$$
   - Poids figés (`dev`) : `w_face = 0.65`, `w_fingerprint = 0.35`.
3. **Mode mono-modal :** si une seule modalité est fournie, le score normalisé de cette modalité est utilisé directement (sans pondération) et le seuil haut effectif est relevé de `single_modality_bump = 0.1` (plafonné à `1.0`). Si les deux sont absentes, la requête est rejetée (`PROBE_MISSING`).

## 4.5 Décision à trois zones et ambiguïté (`backend/app/decision/`)

Paramètres figés (`backend/config/thresholds.json`, version `dev-calibrated-2026-12-18`, SHA-256 `2635b2491f1b601a716920671c27d8a313866c25159284a1b6556969c1f718f8`) :
- `t_low = 0.43517487228837165`
- `t_high = 0.4351748722883717`
- `delta = 0.05` (provisoire, non calibré sur `dev`)
- `single_modality_bump = 0.1`

| Condition sur `S` | Zone | Traitement |
|---|---|---|
| `S < t_low` | `REJECT` | Rejeté (aucune proposition positive) |
| `t_low ≤ S < t_high_eff` | `REVIEW` | Revue manuelle obligatoire |
| `S ≥ t_high_eff` | `ACCEPT` | Candidat proposé, **validation humaine obligatoire (`RG-01`)** |

En identification 1:N, les candidats sont triés par score décroissant puis pseudonyme. Si la marge entre les deux premiers scores est strictement inférieure à `delta`, le candidat en tête est marqué `ambiguous: true` et la zone globale bascule en `REVIEW`. **Une décision signée HMAC distincte est enregistrée par candidat** (reliées par `query_id`) afin que l'opérateur valide ou rejette chaque candidat individuellement.

## 4.6 Limites du pipeline biométrique V1

- **Absence de liveness / anti-spoofing** (détection de présentation reportée en V2).
- **Zone `REVIEW` quasi inexistante** sur les seuils calibrés `dev` (`t_high - t_low = 5.551115123125783e-17`, soit `1.000` ULP).
- **Déchiffrement en mémoire en 1:N** (balayage linéaire des gabarits actifs ; expérimental, adapté aux petites galeries).
- **Sujets chimériques** (`LFW` + `FVC Set B`) et **absence de dégradations réelles de catastrophe**.
- **Licence des poids InsightFace (`buffalo_l`)** : usage recherche/académique uniquement (`❓` à vérifier avant tout usage hors prototype).

# Fingerprint library API inspection

## Inspection environment

- Python: 3.14.4
- `fingerprint-enhancer`: 0.0.14 (MIT)
- `fingerprint-feature-extractor`: 0.0.10 (MIT)
- Versions were read from installed distribution metadata; neither module exposes `__version__`.
- Re-run from the spike environment with `python 01_inspect_apis.py` to print each module's `dir()` and `help()`.

## Enhancement API: `fingerprint_enhancer`

Public functions/classes observed by `dir()`:

- `enhance_fingerprint`
- `fingerprint_image_enhancer`

Installed signature:

```python
enhance_fingerprint(
    img: numpy.ndarray,
    resize: bool = False,
    ridge_segment_blksze: int = 16,
    ridge_segment_thresh: float = 0.1,
    gradient_sigma: int = 1,
    block_sigma: int = 7,
    orient_smooth_sigma: int = 7,
    ridge_freq_blksze: int = 38,
    ridge_freq_windsze: int = 5,
    min_wave_length: int = 5,
    max_wave_length: int = 15,
    relative_scale_factor_x: float = 0.65,
    relative_scale_factor_y: float = 0.65,
    angle_inc: float = 3.0,
    ridge_filter_thresh: int = -3,
    invert_output: bool = False,
) -> numpy.ndarray
```

The installed function annotates both its input and return value as `numpy.ndarray`. `angle_inc` is documented as the angle increment used for Gabor filtering; its unit is not specified in the installed docstring.

## T03.4 enhancement probe

- The installed function was run on ten locally generated synthetic curved-ridge images (96 × 96 pixels), at the original size and after 2× and 3× enlargement using OpenCV cubic interpolation.
- For these synthetic inputs, `enhance_fingerprint` returned a same-shaped `numpy.ndarray` with `bool` dtype and values `False`/`True`. The API annotation specifies `numpy.ndarray`, but not its dtype; check the real dataset before relying on this observation.
- The contact sheets showed continuous binary ridges for this synthetic pattern at all three scales. This is only a smoke test: the artificial pattern does not establish image-quality results for SOCOFing or real fingerprints.
- The script tests enlargement only when the image's longest side is at most 128 pixels. This is a provisional selection heuristic, not a measured property of the dataset.
- Boolean output is converted to 0/255 only for contact-sheet display so both levels are visible; the enhancement result itself is not modified.

## T03.5 minutiae probe

- The extractor's orientation unit is **degrees**, confirmed from the installed implementation's use of `math.degrees(math.atan2(...))`; termination orientations contain one angle and bifurcation orientations contain three.
- A run on ten locally generated 256 × 256 curved sinusoidal images produced termination counts `20, 43, 20, 0, 21, 20, 42, 20, 0, 20`, with zero bifurcations. Eight of ten synthetic samples reached 12 total features, but the overlay showed detections concentrated at the image boundary.
- This synthetic result is not a valid fingerprint-performance measurement and does not establish that the 80% criterion is met on SOCOFing. Re-run with M4's dataset before choosing the minutiae pipeline.
- The package emitted `scikit-image` deprecation warnings for `morphology.square` and the `"Centroid"` region-property key during extraction.

## T03.6 pair-matching prototypes

- Runtime check on OpenCV 5.1.0 confirmed `cv2.SIFT_create`, `cv2.estimateAffinePartial2D`, and `cv2.RANSAC` are available.
- The minutiae prototype aligns centroids by translation, then greedily counts one-to-one positional matches within a 6-pixel tolerance. It deliberately ignores minutiae orientation and is not the final T09 matcher.
- The SIFT prototype uses `cv2.SIFT_create()`, Lowe's ratio 0.75, and `cv2.estimateAffinePartial2D(..., method=cv2.RANSAC)`. Its score is inliers divided by the smaller keypoint count.
- Synthetic-only execution with 20 control pairs per label produced: minutiae mean genuine-control 1.0000, mean impostor-control 0.0560, AUC 1.0000; SIFT mean genuine-control 0.6800, mean impostor-control 0.0000, AUC 1.0000. These generated controls demonstrate execution only and are not biometric performance results.
- `DATA_DIR` and M4's subject/finger pair metadata were unavailable. Real 20+20 pair measurements, SOCOFing separation, and the A/B decision remain pending M4's dataset and confirmed pairing rules.

## Minutiae API: `fingerprint_feature_extractor`

Public minutiae API observed:

```python
extract_minutiae_features(
    img,
    spuriousMinutiaeThresh=10,
    invertImage=False,
    showResult=False,
    saveResult=False,
)
```

The function has no type annotations or docstring. Its implementation returns a 2-tuple `(FeaturesTerm, FeaturesBif)`. A synthetic-image probe observed both values to be lists containing `MinutiaeFeature` instances; the function does not declare a return type. Keep `showResult=False` and `saveResult=False` for the non-interactive, no-output-file path.

The returned feature objects have this constructor and these instance attributes:

```python
MinutiaeFeature(locX, locY, Orientation, Type)
# locX, locY, Orientation, Type
```

Observed semantics in version 0.0.10:

- The extractor passes `(row, col)` as `(locX, locY)`; despite the attribute names, these are row/column coordinates in that order.
- `Orientation` is a list of angles in **degrees**, computed using `-math.degrees(math.atan2(...))`. Terminations have one angle; bifurcations have three. Values are not normalized to a positive range (the synthetic probe produced a negative angle).
- `Type` is `"Termination"` or `"Bifurcation"`.
- `extract_minutiae_features` defaults to `showResult=False` and `saveResult=False` in this installed release.

## Compatibility observation

A synthetic-image extraction probe completed and returned the tuple of lists described above. With the installed `scikit-image` version, it emitted deprecation warnings for `morphology.square` and the `"Centroid"` region-property key. No behavior or performance conclusion is drawn from this synthetic probe.

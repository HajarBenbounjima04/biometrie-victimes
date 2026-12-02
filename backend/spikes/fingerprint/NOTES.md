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

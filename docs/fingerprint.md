# Fingerprint module — T09

## T09.10 — real-data sanity measurements

**Status: measured on a restricted accepted subset; not a representative performance evaluation.**

Run date: 2026-12-05. No quality thresholds were changed.

### Dataset and protocol

- Source: local `DATA_DIR` and `eval/subjects.csv`; 30 `dev` subjects with four fingerprint references each (120 images). The `test` split was not used.
- Pair labels follow the T03/T04 convention: genuine pairs use two different samples from the same subject; impostor pairs use samples from different subjects. Pair selection is deterministic (seed 42).
- The original T03 pair selection yielded 20 genuine and 20 impostor pairs, but 56 of its 66 unique images were rejected by the module's `FP_LOW_CONTRAST` gate, leaving only two genuine scores and no impostor scores.
- A second, explicitly conditional measurement used the quality-passing images only. The 18 accepted images belong to six `dev` subjects; all 20 available same-subject pairs were genuine pairs, and 20 cross-subject pairs were sampled deterministically from the accepted cohort. This meets the 20+20 count but is highly selection-limited.
- FVC inputs are TIFF, while the public T09 decoder accepts BMP/JPEG/PNG signatures. Each selected TIFF was decoded and losslessly encoded as PNG bytes in memory before calling `extract_template`; no image was written to disk. TIFF reading and PNG conversion are excluded from extraction timings.

### Results

| Measure | Result |
|---|---:|
| `dev` fingerprint references checked by the quality gate | 120 |
| Quality-gate passes | 18/120 (15.0%) |
| Quality-gate rejections | 102/120 (`FP_LOW_CONTRAST`) |
| Subjects represented among passing images | 6/30 |
| Templates extracted from passing images | 18/18 |
| Genuine / impostor comparisons scored | 20 / 20 |
| Mean genuine score | 0.025625 |
| Mean impostor score | 0.015625 |
| Pairwise AUC | 0.656250 |
| Mean `extract_template` time (successful calls) | 3,969.512 ms (n=18; median 3,893.033 ms) |
| Mean `compare` time | 0.649 ms (n=40; median 0.467 ms) |

Component checks show that global contrast passed for 104/120 images and orientation coherence for 110/120, while only 18/120 passed the usable-area-ratio threshold; all 18 passed images also passed the full quality gate.

### Interpretation and limitations

- The pair scores are conditional on passing the quality gate and represent only six subjects. They must not be interpreted as dataset-wide biometric performance; the AUC is a small-sample sanity result.
- The high rejection rate is the main blocker: although 20+20 comparisons can be formed from the passing subset, the service currently accepts only 15% of the `dev` fingerprints. The original, unfiltered T03 pair selection could not provide 20+20 service scores.
- The mean extraction time is about 3.97 seconds per accepted query image, while matching is under 1 ms. The plan cites a 1:1 target below 3 seconds; if that target includes query extraction, the current extraction time alone exceeds it. This run does not include storage, decryption, API, or TIFF-conversion time.
- `fingerprint_feature_extractor` emitted `scikit-image` deprecation warnings during the separate T03 minutiae check. The T09 score measurements use the public SIFT-based `extract_template` and `compare` functions.
- No thresholds were adjusted, and no data from the `test` split was used. No subject IDs, file paths, images, templates, or pair-level scores are recorded here.

**Conclusion:** T09.10 produced exploratory measurements for the accepted subset, but the result is insufficient to validate the module on the real dataset. Investigate the quality-gate rejection rate and repeat measurements only after an agreed quality policy; keep the held-out `test` split untouched for final evaluation.

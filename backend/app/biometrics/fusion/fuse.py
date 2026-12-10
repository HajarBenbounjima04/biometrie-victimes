"""Weighted score-level fusion for face and fingerprint scores."""

import math

from .config import load_fusion_config
from .normalize import MinMaxNormalizer
from .types import FusionMode, FusionResult

_CONFIG = load_fusion_config()
_FACE_NORMALIZER = MinMaxNormalizer.from_dict(
    {"min": _CONFIG.face_min, "max": _CONFIG.face_max}
)
_FINGERPRINT_NORMALIZER = MinMaxNormalizer.from_dict(
    {"min": _CONFIG.fp_min, "max": _CONFIG.fp_max}
)


def fuse_scores(face: float | None, fingerprint: float | None) -> FusionResult:
    """Normalize available scores, then combine them using the loaded weights."""
    if face is None and fingerprint is None:
        raise ValueError("at least one modality score is required")

    face_norm = _FACE_NORMALIZER.transform(face) if face is not None else None
    fp_norm = (
        _FINGERPRINT_NORMALIZER.transform(fingerprint)
        if fingerprint is not None
        else None
    )

    if face_norm is not None and fp_norm is not None:
        score = _CONFIG.weights.face * face_norm + _CONFIG.weights.fingerprint * fp_norm
        mode = FusionMode.BOTH
    elif face_norm is not None:
        score = face_norm
        mode = FusionMode.FACE_ONLY
    elif fp_norm is not None:
        score = fp_norm
        mode = FusionMode.FINGERPRINT_ONLY
    else:
        raise RuntimeError("no normalized modality score is available")

    if not math.isfinite(score):
        raise ArithmeticError("fusion produced a non-finite score")
    score = min(1.0, max(0.0, score))
    return FusionResult(
        score=score,
        mode=mode,
        face_norm=face_norm,
        fp_norm=fp_norm,
    )

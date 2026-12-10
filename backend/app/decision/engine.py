"""Three-zone 1:1 decision engine."""

import math

from app.biometrics.fusion.types import FusionMode

from .thresholds import Thresholds, load_thresholds
from .types import Zone

_THRESHOLDS = load_thresholds()


def decide(fused: float, mode: FusionMode) -> Zone:
    """Classify a fused score.

    ``t_low`` is inclusive for REVIEW; ``t_high`` is inclusive for ACCEPT.
    Scores below ``t_low`` are REJECT, and scores in ``[t_low, t_high)``
    are REVIEW. In a single-modality mode, ``t_high`` is increased by the
    configured bump and capped at 1.0 before applying these boundaries.
    """
    if isinstance(fused, bool) or not isinstance(fused, (int, float)):
        raise ValueError("fused score must be a finite number in [0, 1]")
    try:
        score = float(fused)
    except OverflowError as exc:
        raise ValueError("fused score must be a finite number in [0, 1]") from exc
    if not math.isfinite(score) or not 0.0 <= score <= 1.0:
        raise ValueError("fused score must be a finite number in [0, 1]")
    if not isinstance(mode, FusionMode):
        raise ValueError("mode must be a FusionMode")

    thresholds: Thresholds = _THRESHOLDS
    high_threshold = thresholds.t_high
    if mode is not FusionMode.BOTH:
        high_threshold = min(1.0, high_threshold + thresholds.single_modality_bump)

    if score >= high_threshold:
        return Zone.ACCEPT
    if score >= thresholds.t_low:
        return Zone.REVIEW
    return Zone.REJECT

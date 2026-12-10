"""Three-zone 1:1 decision engine."""

import math

from app.biometrics.fusion import fuse_scores
from app.biometrics.fusion.types import FusionMode

from .thresholds import Thresholds, load_thresholds
from .types import CandidateScores, RankedCandidate, Zone

_THRESHOLDS: Thresholds | None = None


def _default_thresholds() -> Thresholds:
    global _THRESHOLDS
    if _THRESHOLDS is None:
        _THRESHOLDS = load_thresholds()
    return _THRESHOLDS


def decide(
    fused: float,
    mode: FusionMode,
    thresholds: Thresholds | None = None,
) -> Zone:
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

    active_thresholds = thresholds if thresholds is not None else _default_thresholds()
    if not isinstance(active_thresholds, Thresholds):
        raise ValueError("thresholds must be a Thresholds instance")

    high_threshold = active_thresholds.t_high
    if mode is not FusionMode.BOTH:
        high_threshold = min(
            1.0,
            high_threshold + active_thresholds.single_modality_bump,
        )

    if score >= high_threshold:
        return Zone.ACCEPT
    if score >= active_thresholds.t_low:
        return Zone.REVIEW
    return Zone.REJECT


def rank_candidates(
    candidates: list[CandidateScores],
    thresholds: Thresholds,
    top_k: int = 5,
) -> list[RankedCandidate]:
    """Fuse, classify, and rank candidates with deterministic tie handling.

    Revoked references are expected to be excluded by storage before reaching
    this function. Scores sort descending, with pseudonym as the tie-breaker;
    Python's stable sort preserves input order when both are equal. Only the
    highest-ranked candidate is marked ambiguous when the margin between the
    top two scores is smaller than ``thresholds.delta``.
    """
    if not isinstance(thresholds, Thresholds):
        raise ValueError("thresholds must be a Thresholds instance")
    if type(top_k) is not int or top_k <= 0:
        raise ValueError("top_k must be a positive integer")

    scored: list[tuple[CandidateScores, float, Zone]] = []
    for candidate in candidates:
        if not isinstance(candidate, CandidateScores):
            raise ValueError("candidates must contain CandidateScores instances")
        fused = fuse_scores(candidate.face, candidate.fingerprint)
        zone = decide(fused.score, fused.mode, thresholds)
        scored.append((candidate, fused.score, zone))

    scored.sort(key=lambda result: (-result[1], result[0].pseudonym))
    ambiguous = (
        len(scored) > 1 and scored[0][1] - scored[1][1] < thresholds.delta
    )
    return [
        RankedCandidate(
            pseudonym=candidate.pseudonym,
            fused_score=score,
            zone=zone,
            rank=rank,
            ambiguous=rank == 1 and ambiguous,
        )
        for rank, (candidate, score, zone) in enumerate(scored[:top_k], start=1)
    ]

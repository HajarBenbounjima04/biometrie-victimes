"""Public decision service for verification and identification endpoints."""

from app.biometrics.fusion import fuse_scores

from .engine import decide, rank_candidates
from .thresholds import Thresholds, load_thresholds
from .types import CandidateScores, DecisionResult, RankedCandidate

_THRESHOLDS: Thresholds = load_thresholds()


def decide_verification(
    face: float | None,
    fingerprint: float | None,
) -> DecisionResult:
    """Return a 1:1 decision containing scores and metadata, not biometrics."""
    fused = fuse_scores(face, fingerprint)
    zone = decide(fused.score, fused.mode, _THRESHOLDS)
    return DecisionResult(
        zone=zone,
        fused_score=fused.score,
        mode=fused.mode.value,
        thresholds_version=_THRESHOLDS.version,
    )


def decide_identification(
    candidates: list[CandidateScores],
    top_k: int = 5,
) -> list[RankedCandidate]:
    """Rank candidates and return pseudonyms, scores, zones, and ranks only."""
    return rank_candidates(candidates, _THRESHOLDS, top_k)

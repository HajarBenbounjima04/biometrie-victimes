"""Public decision service for verification and identification endpoints."""

from app.biometrics.fusion import fuse_scores

from .engine import decide, rank_candidates
from .thresholds import AuditHook, Thresholds, load_thresholds
from .types import CandidateScores, DecisionResult, RankedCandidate

_THRESHOLDS: Thresholds | None = None


def initialize_decision_service(
    *,
    audit_hook: AuditHook | None = None,
) -> Thresholds:
    """Load and cache thresholds, optionally reporting the loaded version."""
    global _THRESHOLDS
    _THRESHOLDS = load_thresholds(audit_hook=audit_hook)
    return _THRESHOLDS


def _get_thresholds() -> Thresholds:
    if _THRESHOLDS is None:
        return initialize_decision_service()
    return _THRESHOLDS


def decide_verification(
    face: float | None,
    fingerprint: float | None,
) -> DecisionResult:
    """Return a 1:1 decision containing scores and metadata, not biometrics."""
    thresholds = _get_thresholds()
    fused = fuse_scores(face, fingerprint)
    zone = decide(fused.score, fused.mode, thresholds)
    return DecisionResult(
        zone=zone,
        fused_score=fused.score,
        mode=fused.mode.value,
        thresholds_version=thresholds.version,
    )


def decide_identification(
    candidates: list[CandidateScores],
    top_k: int = 5,
) -> list[RankedCandidate]:
    """Rank candidates and return pseudonyms, scores, zones, and ranks only."""
    return rank_candidates(candidates, _get_thresholds(), top_k)

import pytest
from pydantic import ValidationError

from app.decision import (
    CandidateScores,
    DecisionResult,
    RankedCandidate,
    Zone,
)


def test_decision_types_model_api_data():
    decision = DecisionResult(
        zone=Zone.ACCEPT,
        fused_score=0.9,
        mode="BOTH",
        thresholds_version="thresholds-v1",
    )
    candidate = CandidateScores(pseudonym="subject-42", face=0.8, fingerprint=0.7)
    ranked = RankedCandidate(
        pseudonym="subject-42",
        fused_score=0.75,
        zone=Zone.REVIEW,
        rank=1,
        ambiguous=True,
    )

    assert decision.zone is Zone.ACCEPT
    assert candidate.pseudonym == "subject-42"
    assert ranked.rank == 1


def test_candidate_scores_allow_missing_modalities():
    candidate = CandidateScores(pseudonym="subject-only-face", face=0.6)

    assert candidate.face == 0.6
    assert candidate.fingerprint is None


@pytest.mark.parametrize(
    ("model", "field"),
    [
        (DecisionResult(zone="REJECT", fused_score=0.1, mode="FACE_ONLY", thresholds_version="v1"), "zone"),
        (CandidateScores(pseudonym="subject-1"), "pseudonym"),
        (
            RankedCandidate(
                pseudonym="subject-1",
                fused_score=0.5,
                zone="REVIEW",
                rank=2,
                ambiguous=False,
            ),
            "rank",
        ),
    ],
)
def test_decision_models_are_frozen(model, field):
    with pytest.raises(ValidationError):
        setattr(model, field, None)

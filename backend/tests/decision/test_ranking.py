import importlib

import pytest

from app.biometrics.fusion import FusionConfig
from app.biometrics.fusion.normalize import MinMaxNormalizer
from app.decision import (
    CandidateScores,
    RankedCandidate,
    Thresholds,
    Zone,
    rank_candidates,
)

fusion_module = importlib.import_module("app.biometrics.fusion.fuse")


@pytest.fixture(autouse=True)
def _synthetic_fusion_config(monkeypatch):
    """Isole les scores synthétiques des bornes calibrées sur le jeu dev."""
    config = FusionConfig.model_validate(
        {
            "weights": {"face": 0.5, "fingerprint": 0.5},
            "face_min": -1.0,
            "face_max": 1.0,
            "fp_min": 0.0,
            "fp_max": 1.0,
            "version": "test-v1",
            "provisional": True,
        }
    )
    monkeypatch.setattr(fusion_module, "_CONFIG", config)
    monkeypatch.setattr(
        fusion_module,
        "_FACE_NORMALIZER",
        MinMaxNormalizer.from_dict({"min": -1.0, "max": 1.0}),
    )
    monkeypatch.setattr(
        fusion_module,
        "_FINGERPRINT_NORMALIZER",
        MinMaxNormalizer.from_dict({"min": 0.0, "max": 1.0}),
    )


def _thresholds(**overrides):
    values = {
        "t_low": 0.4,
        "t_high": 0.75,
        "delta": 0.05,
        "single_modality_bump": 0.1,
        "version": "test-v1",
        "provisional": True,
    }
    values.update(overrides)
    return Thresholds.model_validate(values)


def _candidate(pseudonym, fingerprint):
    return CandidateScores(pseudonym=pseudonym, fingerprint=fingerprint)


def test_rank_candidates_returns_empty_for_empty_input():
    assert rank_candidates([], _thresholds()) == []


def test_rank_candidates_handles_one_candidate_without_ambiguity():
    ranked = rank_candidates([_candidate("subject-a", 0.8)], _thresholds())

    assert ranked == [
        RankedCandidate(
            pseudonym="subject-a",
            fused_score=0.8,
            zone=Zone.REVIEW,
            rank=1,
            ambiguous=False,
        )
    ]


def test_rank_candidates_limits_results_and_ranks_by_score():
    candidates = [
        _candidate("subject-low", 0.5),
        _candidate("subject-high", 0.9),
        _candidate("subject-mid", 0.7),
    ]

    ranked = rank_candidates(candidates, _thresholds(), top_k=2)

    assert [candidate.pseudonym for candidate in ranked] == [
        "subject-high",
        "subject-mid",
    ]
    assert [candidate.rank for candidate in ranked] == [1, 2]
    assert len(rank_candidates(candidates, _thresholds(), top_k=5)) == 3


def test_rank_candidates_breaks_score_ties_by_pseudonym_stably():
    candidates = [
        _candidate("subject-z", 0.8),
        _candidate("subject-b", 0.8),
        _candidate("subject-a", 0.8),
    ]

    ranked = rank_candidates(candidates, _thresholds(), top_k=3)

    assert [candidate.pseudonym for candidate in ranked] == [
        "subject-a",
        "subject-b",
        "subject-z",
    ]
    assert ranked[0].ambiguous is True
    assert all(candidate.ambiguous is False for candidate in ranked[1:])


def test_rank_candidates_marks_top_result_ambiguous_when_margin_is_below_delta():
    candidates = [_candidate("subject-a", 0.8), _candidate("subject-b", 0.77)]

    ranked = rank_candidates(candidates, _thresholds(), top_k=1)

    assert len(ranked) == 1
    assert ranked[0].ambiguous is True


def test_rank_candidates_does_not_mark_margin_equal_to_delta_ambiguous():
    candidates = [_candidate("subject-a", 0.75), _candidate("subject-b", 0.5)]

    ranked = rank_candidates(candidates, _thresholds(delta=0.25))

    assert ranked[0].ambiguous is False


def test_rank_candidates_uses_the_supplied_thresholds_for_zones():
    candidates = [_candidate("subject-a", 0.8)]

    ranked = rank_candidates(
        candidates,
        _thresholds(t_high=0.9, single_modality_bump=0.0),
    )

    assert ranked[0].zone is Zone.REVIEW


@pytest.mark.parametrize("top_k", [0, -1, True, 1.5])
def test_rank_candidates_rejects_invalid_top_k(top_k):
    with pytest.raises(ValueError, match="top_k must be a positive integer"):
        rank_candidates([], _thresholds(), top_k=top_k)


def test_rank_candidates_supports_face_and_fingerprint_scores():
    candidates = [
        CandidateScores(pseudonym="face-only", face=0.5),
        CandidateScores(pseudonym="fingerprint-only", fingerprint=0.7),
    ]

    ranked = rank_candidates(candidates, _thresholds(), top_k=2)

    assert ranked[0].pseudonym == "face-only"
    assert ranked[0].zone is Zone.REVIEW
    assert ranked[1].pseudonym == "fingerprint-only"
    assert ranked[1].zone is Zone.REVIEW
    assert all(candidate.ambiguous is False for candidate in ranked)

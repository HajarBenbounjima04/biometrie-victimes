import pytest

from app.biometrics.fusion import (
    FusionMode,
    fuse_scores,
    load_fusion_config,
)
from app.decision import CandidateScores, Thresholds, Zone, decide, rank_candidates


def _thresholds(**overrides):
    values = {
        "t_low": 0.4,
        "t_high": 0.75,
        "delta": 0.0625,
        "single_modality_bump": 0.1,
        "version": "independent-test-v1",
        "provisional": True,
    }
    values.update(overrides)
    return Thresholds.model_validate(values)


def test_fusion_maps_configured_score_boundaries_to_zero_and_one():
    config = load_fusion_config()

    at_minimum = fuse_scores(face=config.face_min, fingerprint=config.fp_min)
    at_maximum = fuse_scores(face=config.face_max, fingerprint=config.fp_max)

    assert at_minimum.face_norm == 0.0
    assert at_minimum.fp_norm == 0.0
    assert at_minimum.score == pytest.approx(0.0)
    assert at_maximum.face_norm == 1.0
    assert at_maximum.fp_norm == 1.0
    assert at_maximum.score == pytest.approx(1.0)


@pytest.mark.parametrize(
    ("score", "expected_zone"),
    [
        (0.3999, Zone.REJECT),
        (0.4, Zone.REVIEW),
        (0.7499, Zone.REVIEW),
        (0.75, Zone.ACCEPT),
    ],
)
def test_decision_zone_boundaries(score, expected_zone):
    assert decide(score, FusionMode.BOTH, _thresholds()) is expected_zone


@pytest.mark.parametrize(
    ("face", "fingerprint", "expected_mode", "available_field"),
    [
        (0.8, None, FusionMode.FACE_ONLY, "face_norm"),
        (None, 0.6, FusionMode.FINGERPRINT_ONLY, "fp_norm"),
    ],
)
def test_fusion_falls_back_to_the_single_available_modality(
    face,
    fingerprint,
    expected_mode,
    available_field,
):
    result = fuse_scores(face=face, fingerprint=fingerprint)

    assert result.mode is expected_mode
    assert getattr(result, available_field) is not None
    assert result.score == getattr(result, available_field)
    if face is None:
        assert result.face_norm is None
    if fingerprint is None:
        assert result.fp_norm is None


@pytest.mark.parametrize("mode", [FusionMode.FACE_ONLY, FusionMode.FINGERPRINT_ONLY])
def test_single_modality_decision_raises_the_accept_threshold(mode):
    thresholds = _thresholds()

    assert decide(thresholds.t_high, mode, thresholds) is Zone.REVIEW
    assert (
        decide(thresholds.t_high + thresholds.single_modality_bump, mode, thresholds)
        is Zone.ACCEPT
    )


@pytest.mark.parametrize(
    ("delta_extra", "expected_ambiguous"),
    [(0.0, False), (0.01, True)],
)
def test_identification_ambiguity_uses_strict_margin_delta(delta_extra, expected_ambiguous):
    config = load_fusion_config()
    top_score = config.fp_min + 0.8125 * (config.fp_max - config.fp_min)
    runner_up_score = config.fp_min + 0.75 * (config.fp_max - config.fp_min)
    margin = fuse_scores(None, top_score).score - fuse_scores(None, runner_up_score).score
    thresholds = _thresholds(delta=margin + delta_extra)
    candidates = [
        CandidateScores(pseudonym="top", fingerprint=top_score),
        CandidateScores(pseudonym="runner-up", fingerprint=runner_up_score),
    ]

    ranked = rank_candidates(candidates, thresholds, top_k=2)

    assert [candidate.pseudonym for candidate in ranked] == ["top", "runner-up"]
    assert [candidate.ambiguous for candidate in ranked] == [
        expected_ambiguous,
        False,
    ]

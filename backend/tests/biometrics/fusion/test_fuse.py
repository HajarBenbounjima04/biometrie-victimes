import importlib
import math

import pytest

from app.biometrics.fusion import FusionConfig, FusionMode, fuse_scores
from app.biometrics.fusion.normalize import MinMaxNormalizer

fuse_module = importlib.import_module("app.biometrics.fusion.fuse")


@pytest.fixture(autouse=True)
def _synthetic_fusion_config(monkeypatch):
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
    monkeypatch.setattr(fuse_module, "_CONFIG", config)
    monkeypatch.setattr(
        fuse_module,
        "_FACE_NORMALIZER",
        MinMaxNormalizer.from_dict({"min": -1.0, "max": 1.0}),
    )
    monkeypatch.setattr(
        fuse_module,
        "_FINGERPRINT_NORMALIZER",
        MinMaxNormalizer.from_dict({"min": 0.0, "max": 1.0}),
    )


def test_fuse_scores_normalizes_and_applies_loaded_weights():
    result = fuse_scores(face=0.8, fingerprint=0.6)

    assert result.score == pytest.approx(0.75)
    assert math.isfinite(result.score)
    assert 0.0 <= result.score <= 1.0
    assert result.mode is FusionMode.BOTH
    assert result.face_norm == pytest.approx(0.9)
    assert result.fp_norm == pytest.approx(0.6)


def test_fuse_scores_returns_normalized_face_score_when_fingerprint_missing():
    result = fuse_scores(face=0.8, fingerprint=None)

    assert result.score == pytest.approx(0.9)
    assert result.mode is FusionMode.FACE_ONLY
    assert result.face_norm == pytest.approx(0.9)
    assert result.fp_norm is None


def test_fuse_scores_returns_normalized_fingerprint_when_face_missing():
    result = fuse_scores(face=None, fingerprint=0.6)

    assert result.score == pytest.approx(0.6)
    assert result.mode is FusionMode.FINGERPRINT_ONLY
    assert result.face_norm is None
    assert result.fp_norm == pytest.approx(0.6)


def test_fuse_scores_rejects_both_modalities_missing():
    with pytest.raises(ValueError, match="at least one modality"):
        fuse_scores(face=None, fingerprint=None)


@pytest.mark.parametrize(
    ("face_weight", "fingerprint_weight", "expected"),
    [(1.0, 0.0, 0.9), (0.0, 1.0, 0.6)],
)
def test_fuse_scores_supports_single_modality_weights(
    monkeypatch,
    face_weight,
    fingerprint_weight,
    expected,
):
    config = FusionConfig.model_validate(
        {
            "weights": {"face": face_weight, "fingerprint": fingerprint_weight},
            "face_min": -1.0,
            "face_max": 1.0,
            "fp_min": 0.0,
            "fp_max": 1.0,
            "version": "test-v1",
            "provisional": True,
        }
    )
    monkeypatch.setattr(fuse_module, "_CONFIG", config)

    result = fuse_scores(face=0.8, fingerprint=0.6)

    assert result.score == pytest.approx(expected)


def test_fuse_scores_clips_scores_outside_configured_bounds():
    result = fuse_scores(face=-2.0, fingerprint=2.0)

    assert result.score == pytest.approx(0.5)
    assert result.face_norm == 0.0
    assert result.fp_norm == 1.0


@pytest.mark.parametrize("invalid", [math.nan, math.inf, -math.inf])
def test_fuse_scores_rejects_non_finite_scores(invalid):
    with pytest.raises(ValueError, match="finite"):
        fuse_scores(face=invalid, fingerprint=0.5)

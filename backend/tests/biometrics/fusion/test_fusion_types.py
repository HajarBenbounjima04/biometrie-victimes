import pytest
from pydantic import ValidationError

from app.biometrics.fusion import FusionMode, FusionResult


def test_fusion_result_models_modes_and_optional_scores():
    result = FusionResult(
        score=0.75,
        mode=FusionMode.BOTH,
        face_norm=0.8,
        fp_norm=0.7,
    )

    assert result.score == 0.75
    assert result.mode is FusionMode.BOTH
    assert result.face_norm == 0.8
    assert result.fp_norm == 0.7


def test_fusion_result_is_frozen():
    result = FusionResult(score=0.4, mode=FusionMode.FACE_ONLY)

    with pytest.raises(ValidationError):
        result.score = 0.5


def test_fusion_result_optional_scores_default_to_none():
    result = FusionResult(score=0.2, mode=FusionMode.FINGERPRINT_ONLY)

    assert result.face_norm is None
    assert result.fp_norm is None

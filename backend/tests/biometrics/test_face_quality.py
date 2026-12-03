# backend/tests/biometrics/test_face_quality.py
import cv2
import numpy as np
import pytest

from app.biometrics.errors import FACE_BLURRY, FACE_TOO_SMALL, AcquisitionError
from app.biometrics.face.quality import assess_quality, laplacian_variance


def _textured(size: int = 300) -> np.ndarray:
    rng = np.random.default_rng(0)
    return rng.integers(0, 256, size=(size, size, 3), dtype=np.uint8)


def test_blur_lowers_laplacian_variance():
    sharp = _textured()
    blurred = cv2.GaussianBlur(sharp, (0, 0), 5)
    assert laplacian_variance(sharp) > 10 * laplacian_variance(blurred)


def test_sharp_large_face_is_accepted():
    img = _textured()
    report = assess_quality(img, (50, 50, 250, 250), 0.95)
    assert report.face_px == 200
    assert 0.0 <= report.score <= 1.0
    assert "embedding" not in repr(report)


def test_small_face_is_rejected():
    with pytest.raises(AcquisitionError) as exc:
        assess_quality(_textured(), (10, 10, 60, 60), 0.95)  # 50 px < 80 px
    assert exc.value.code == FACE_TOO_SMALL


def test_blurry_face_is_rejected():
    blurred = cv2.GaussianBlur(_textured(), (0, 0), 8)
    with pytest.raises(AcquisitionError) as exc:
        assess_quality(blurred, (50, 50, 250, 250), 0.95)
    assert exc.value.code == FACE_BLURRY


def test_str_of_error_does_not_leak_technical_detail():
    with pytest.raises(AcquisitionError) as exc:
        assess_quality(_textured(), (10, 10, 60, 60), 0.95)
    assert "px" not in str(exc.value)
    assert exc.value.code == FACE_TOO_SMALL


def test_low_detector_confidence_is_rejected():
    with pytest.raises(AcquisitionError) as exc:
        assess_quality(_textured(), (50, 50, 250, 250), 0.2)
    assert exc.value.code == "FACE_LOW_CONFIDENCE"

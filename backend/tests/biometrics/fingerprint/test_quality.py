import numpy as np
import pytest

from app.biometrics.fingerprint.errors import FP_LOW_CONTRAST, FP_TOO_SMALL, AcquisitionError
from app.biometrics.fingerprint.io import decode_image
from app.biometrics.fingerprint.quality import (
    QUALITY_BLOCK_SIZE,
    QUALITY_BLOCK_VARIANCE_THRESHOLD,
    QUALITY_MIN_GLOBAL_STD,
    QUALITY_MIN_MEDIAN_ORIENTATION_COHERENCE,
    QUALITY_MIN_SIDE,
    QUALITY_MIN_USABLE_AREA_RATIO,
    QualityReport,
    check_quality,
)


def test_uniform_image_is_rejected_without_leaking_image_data():
    image = np.full((256, 256), 127, dtype=np.uint8)

    with pytest.raises(AcquisitionError) as exc:
        check_quality(image)

    assert exc.value.code == FP_LOW_CONTRAST
    assert exc.value.message == "image quality is insufficient"


def test_synthetic_ridges_pass_quality_gate(synthetic_fingerprint):
    report = check_quality(decode_image(synthetic_fingerprint))

    assert isinstance(report, QualityReport)
    assert (report.width, report.height) == (256, 256)
    assert report.contrast_std >= QUALITY_MIN_GLOBAL_STD
    assert report.usable_area_ratio >= QUALITY_MIN_USABLE_AREA_RATIO
    assert (
        report.median_orientation_coherence
        >= QUALITY_MIN_MEDIAN_ORIENTATION_COHERENCE
    )


def test_high_variance_random_noise_is_rejected_by_orientation_coherence():
    image = (
        np.random.default_rng(42).random((256, 256)) < 0.15
    ).astype(np.uint8) * 255
    blocks = image.reshape(
        256 // QUALITY_BLOCK_SIZE,
        QUALITY_BLOCK_SIZE,
        256 // QUALITY_BLOCK_SIZE,
        QUALITY_BLOCK_SIZE,
    ).transpose(0, 2, 1, 3)
    usable_area_ratio = float(
        np.mean(
            np.var(blocks, axis=(2, 3)) > QUALITY_BLOCK_VARIANCE_THRESHOLD
        )
    )

    assert float(image.std()) >= QUALITY_MIN_GLOBAL_STD
    assert usable_area_ratio >= QUALITY_MIN_USABLE_AREA_RATIO
    with pytest.raises(AcquisitionError) as exc:
        check_quality(image)
    assert exc.value.code == FP_LOW_CONTRAST
    assert exc.value.message == "image quality is insufficient"


def test_image_below_minimum_side_is_rejected():
    image = np.zeros((QUALITY_MIN_SIDE - 1, QUALITY_MIN_SIDE), dtype=np.uint8)

    with pytest.raises(AcquisitionError) as exc:
        check_quality(image)

    assert exc.value.code == FP_TOO_SMALL

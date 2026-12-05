import numpy as np
import pytest

from app.biometrics.fingerprint.errors import FP_LOW_CONTRAST, AcquisitionError
from app.biometrics.fingerprint.io import decode_image
from app.biometrics.fingerprint.preprocess import preprocess


def test_preprocess_is_deterministic(synthetic_fingerprint):
    image = decode_image(synthetic_fingerprint)

    first_result = preprocess(image)
    second_result = preprocess(image)

    assert np.array_equal(first_result, second_result)


def test_preprocess_preserves_shape_and_returns_grayscale_uint8(synthetic_fingerprint):
    image = decode_image(synthetic_fingerprint)

    result = preprocess(image)

    assert result.shape == image.shape
    assert result.ndim == 2
    assert result.dtype == np.uint8


def test_low_contrast_image_raises_controlled_acquisition_error():
    image = np.full((256, 256), 127, dtype=np.uint8)

    with pytest.raises(AcquisitionError) as exc:
        preprocess(image)

    assert exc.value.code == FP_LOW_CONTRAST
    assert exc.value.message == "image quality is insufficient"

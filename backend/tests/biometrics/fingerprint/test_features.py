import cv2
import numpy as np
import pytest

from app.biometrics.fingerprint.errors import FP_TOO_FEW_MINUTIAE, AcquisitionError
from app.biometrics.fingerprint.features import MAX_FEATURES, MIN_FEATURES, extract_features


@pytest.fixture
def textured_image():
    rng = np.random.default_rng(42)
    image = rng.integers(0, 256, (256, 256), dtype=np.uint8)
    return cv2.GaussianBlur(image, (3, 3), 0.6)


def test_extract_features_returns_aligned_float32_arrays_within_cap(textured_image):
    keypoints_xy, descriptors = extract_features(textured_image)

    assert MIN_FEATURES <= len(keypoints_xy) <= MAX_FEATURES
    assert descriptors.shape == (len(keypoints_xy), 128)
    assert keypoints_xy.shape == (len(descriptors), 2)
    assert keypoints_xy.dtype == np.float32
    assert descriptors.dtype == np.float32


def test_extract_features_is_deterministic(textured_image):
    first_points, first_descriptors = extract_features(textured_image)
    second_points, second_descriptors = extract_features(textured_image)

    assert np.array_equal(first_points, second_points)
    assert np.array_equal(first_descriptors, second_descriptors)


def test_extract_features_rejects_image_with_too_few_features():
    image = np.full((256, 256), 127, dtype=np.uint8)

    with pytest.raises(AcquisitionError) as exc:
        extract_features(image)

    assert exc.value.code == FP_TOO_FEW_MINUTIAE
    assert exc.value.message == "image contains too few fingerprint features"


@pytest.mark.parametrize(
    "image",
    [
        np.zeros((32, 32, 3), dtype=np.uint8),
        np.zeros((32, 32), dtype=np.float32),
    ],
)
def test_extract_features_rejects_non_grayscale_uint8_input(image):
    with pytest.raises(ValueError, match="2D uint8 grayscale"):
        extract_features(image)

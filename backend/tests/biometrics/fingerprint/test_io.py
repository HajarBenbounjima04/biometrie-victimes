"""Tests de décodage ajoutés en T09.2."""

import cv2
import numpy as np


def test_synthetic_fingerprint_fixture_encodes_sinusoidal_ridges(synthetic_fingerprint):
    image = cv2.imdecode(
        np.frombuffer(synthetic_fingerprint, dtype=np.uint8),
        cv2.IMREAD_GRAYSCALE,
    )

    assert image is not None
    assert image.shape == (256, 256)
    assert image.min() < 10
    assert image.max() > 245

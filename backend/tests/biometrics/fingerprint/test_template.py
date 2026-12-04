from dataclasses import FrozenInstanceError

import numpy as np
import pytest

from app.biometrics.fingerprint import FingerprintTemplate


def test_fingerprint_template_is_frozen_and_keeps_float32_features():
    keypoints_xy = np.array([[10, 20]], dtype=np.float32)
    descriptors = np.zeros((1, 128), dtype=np.float32)
    template = FingerprintTemplate(
        version=1,
        keypoints_xy=keypoints_xy,
        descriptors=descriptors,
        width=256,
        height=256,
    )

    assert np.array_equal(template.keypoints_xy, keypoints_xy)
    assert template.keypoints_xy.dtype == np.float32
    assert template.descriptors.dtype == np.float32
    assert (template.width, template.height) == (256, 256)
    with pytest.raises(FrozenInstanceError):
        setattr(template, "version", 2)
    with pytest.raises(ValueError):
        template.descriptors[0, 0] = 1


def test_fingerprint_template_rejects_mismatched_feature_counts():
    with pytest.raises(ValueError, match="one row per keypoint"):
        FingerprintTemplate(
            version=1,
            keypoints_xy=np.zeros((2, 2), dtype=np.float32),
            descriptors=np.zeros((1, 128), dtype=np.float32),
            width=256,
            height=256,
        )

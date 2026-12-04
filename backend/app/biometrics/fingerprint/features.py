"""Extraction déterministe de points et descripteurs SIFT."""

import cv2
import numpy as np

from .errors import FP_TOO_FEW_MINUTIAE, AcquisitionError

MIN_FEATURES = 12
MAX_FEATURES = 80
SIFT_DESCRIPTOR_SIZE = 128


def extract_features(img: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Extract sorted SIFT coordinates and descriptors from a grayscale image."""
    if not isinstance(img, np.ndarray) or img.ndim != 2 or img.dtype != np.uint8:
        raise ValueError("img must be a 2D uint8 grayscale array")

    sift = cv2.SIFT_create(nfeatures=MAX_FEATURES)
    keypoints, descriptors = sift.detectAndCompute(img, None)
    if descriptors is None or len(keypoints) < MIN_FEATURES:
        raise AcquisitionError(
            FP_TOO_FEW_MINUTIAE,
            "image contains too few fingerprint features",
        )
    if len(keypoints) != descriptors.shape[0]:
        raise RuntimeError("SIFT returned a different number of keypoints and descriptors")

    order = sorted(
        range(len(keypoints)),
        key=lambda index: (
            -keypoints[index].response,
            keypoints[index].pt[1],
            keypoints[index].pt[0],
            keypoints[index].size,
            keypoints[index].angle,
            keypoints[index].octave,
            keypoints[index].class_id,
        ),
    )[:MAX_FEATURES]
    keypoints_xy = np.asarray(
        [keypoints[index].pt for index in order],
        dtype=np.float32,
    )
    selected_descriptors = np.asarray(descriptors[order], dtype=np.float32)
    return keypoints_xy, selected_descriptors

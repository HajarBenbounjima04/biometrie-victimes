"""Appariement symétrique de descripteurs SIFT avec RANSAC."""

import cv2
import numpy as np

from .template import FingerprintTemplate

LOWE_RATIO = 0.75
MIN_RANSAC_MATCHES = 3


def match_score(a: FingerprintTemplate, b: FingerprintTemplate) -> float:
    """Return a symmetric SIFT/RANSAC score in the range [0, 1]."""
    count_a = a.keypoints_xy.shape[0]
    count_b = b.keypoints_xy.shape[0]
    denominator = min(count_a, count_b)
    if denominator == 0:
        return 0.0
    if a.descriptors.shape[1] != b.descriptors.shape[1]:
        raise ValueError("SIFT descriptor dimensions must match")

    matcher = cv2.BFMatcher(cv2.NORM_L2)
    matches_ab = matcher.knnMatch(a.descriptors, b.descriptors, k=2)
    matches_ba = matcher.knnMatch(b.descriptors, a.descriptors, k=2)
    pairs_ab = {
        (pair[0].queryIdx, pair[0].trainIdx)
        for pair in matches_ab
        if len(pair) == 2 and pair[0].distance < LOWE_RATIO * pair[1].distance
    }
    pairs_ba = {
        (pair[0].trainIdx, pair[0].queryIdx)
        for pair in matches_ba
        if len(pair) == 2 and pair[0].distance < LOWE_RATIO * pair[1].distance
    }
    mutual_matches = sorted(pairs_ab & pairs_ba)
    if len(mutual_matches) < MIN_RANSAC_MATCHES:
        return 0.0

    points_a = np.asarray(
        [a.keypoints_xy[index_a] for index_a, _ in mutual_matches],
        dtype=np.float32,
    ).reshape(-1, 1, 2)
    points_b = np.asarray(
        [b.keypoints_xy[index_b] for _, index_b in mutual_matches],
        dtype=np.float32,
    ).reshape(-1, 1, 2)
    _, inlier_mask = cv2.estimateAffinePartial2D(
        points_a,
        points_b,
        method=cv2.RANSAC,
    )
    if inlier_mask is None:
        return 0.0

    inlier_count = int(np.count_nonzero(inlier_mask))
    return min(1.0, inlier_count / denominator)

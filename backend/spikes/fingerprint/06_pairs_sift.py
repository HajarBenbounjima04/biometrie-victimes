# backend/spikes/fingerprint/06_pairs_sift.py
from typing import Any

import cv2
import numpy as np

from pair_metrics import print_summary


SEED = 42
PAIR_COUNT = 20
IMAGE_SIDE = 256
LOWE_RATIO = 0.75


def synthetic_texture(seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    texture = rng.integers(0, 256, (IMAGE_SIDE, IMAGE_SIDE), dtype=np.uint8)
    return cv2.GaussianBlur(texture, (3, 3), 0.6)


def transformed_texture(image: np.ndarray, seed: int) -> np.ndarray:
    matrix = cv2.getRotationMatrix2D(
        (IMAGE_SIDE / 2, IMAGE_SIDE / 2),
        angle=2.0 + seed % 6,
        scale=1.0,
    )
    matrix[0, 2] += seed % 5 - 2
    matrix[1, 2] += seed % 7 - 3
    return cv2.warpAffine(
        image,
        matrix,
        (IMAGE_SIDE, IMAGE_SIDE),
        flags=cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=127,
    )


def detect_sift(image: np.ndarray, sift: Any) -> tuple[list[Any], np.ndarray | None]:
    keypoints, descriptors = sift.detectAndCompute(image, None)
    return keypoints, descriptors


def sift_score(
    features_a: tuple[list[Any], np.ndarray | None],
    features_b: tuple[list[Any], np.ndarray | None],
    matcher: Any,
) -> float:
    keypoints_a, descriptors_a = features_a
    keypoints_b, descriptors_b = features_b
    denominator = min(len(keypoints_a), len(keypoints_b))
    if denominator == 0 or descriptors_a is None or descriptors_b is None:
        return 0.0

    knn_matches = matcher.knnMatch(descriptors_a, descriptors_b, k=2)
    good_matches = [
        pair[0]
        for pair in knn_matches
        if len(pair) == 2 and pair[0].distance < LOWE_RATIO * pair[1].distance
    ]
    if len(good_matches) < 3:
        return 0.0

    points_a = np.float32(
        [keypoints_a[match.queryIdx].pt for match in good_matches]
    ).reshape(-1, 1, 2)
    points_b = np.float32(
        [keypoints_b[match.trainIdx].pt for match in good_matches]
    ).reshape(-1, 1, 2)
    _, inlier_mask = cv2.estimateAffinePartial2D(
        points_a,
        points_b,
        method=cv2.RANSAC,
    )
    inlier_count = 0 if inlier_mask is None else int(np.count_nonzero(inlier_mask))
    return min(1.0, inlier_count / denominator)


def main() -> None:
    if not callable(getattr(cv2, "SIFT_create", None)):
        raise RuntimeError("The installed OpenCV build does not expose SIFT_create().")

    sift = cv2.SIFT_create()
    matcher = cv2.BFMatcher(cv2.NORM_L2)
    images = [synthetic_texture(SEED + index) for index in range(PAIR_COUNT)]
    features = [detect_sift(image, sift) for image in images]

    genuine_scores = []
    impostor_scores = []
    for index in range(PAIR_COUNT):
        transformed = transformed_texture(images[index], SEED + index)
        transformed_features = detect_sift(transformed, sift)
        genuine_scores.append(sift_score(features[index], transformed_features, matcher))
        impostor_scores.append(
            sift_score(features[index], features[(index + 1) % PAIR_COUNT], matcher)
        )

    print("Synthetic-only SIFT controls; not biometric performance results.")
    print("Prototype: Lowe ratio 0.75, affine partial transform with RANSAC.")
    print_summary("SIFT score", genuine_scores, impostor_scores)


if __name__ == "__main__":
    main()

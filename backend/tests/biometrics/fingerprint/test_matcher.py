import time

import cv2
import numpy as np
import pytest

from app.biometrics.fingerprint import FingerprintTemplate
from app.biometrics.fingerprint.matcher import match_score

FEATURE_COUNT = 80
DESCRIPTOR_SIZE = 128
IMAGE_SIDE = 256


def make_template(seed: int, count: int = FEATURE_COUNT) -> FingerprintTemplate:
    rng = np.random.default_rng(seed)
    keypoints_xy = rng.uniform(40, IMAGE_SIDE - 40, (count, 2)).astype(np.float32)
    descriptors = rng.random((count, DESCRIPTOR_SIZE), dtype=np.float32)
    return FingerprintTemplate(
        version=1,
        keypoints_xy=keypoints_xy,
        descriptors=descriptors,
        width=IMAGE_SIDE,
        height=IMAGE_SIDE,
    )


def rotate_and_translate(template: FingerprintTemplate) -> FingerprintTemplate:
    matrix = cv2.getRotationMatrix2D((IMAGE_SIDE / 2, IMAGE_SIDE / 2), 12, 1)
    matrix[0, 2] += 4
    matrix[1, 2] -= 3
    keypoints_xy = cv2.transform(
        template.keypoints_xy.reshape(1, -1, 2),
        matrix,
    ).reshape(-1, 2)
    return FingerprintTemplate(
        version=template.version,
        keypoints_xy=keypoints_xy,
        descriptors=template.descriptors,
        width=template.width,
        height=template.height,
    )


def test_identical_template_matches_with_a_high_score():
    template = make_template(42)

    assert match_score(template, template) >= 0.95


def test_rotated_and_translated_template_matches():
    template = make_template(42)
    transformed = rotate_and_translate(template)

    assert match_score(template, transformed) >= 0.8


def test_unrelated_templates_have_a_low_score():
    first = make_template(42)
    second = make_template(43)

    assert match_score(first, second) <= 0.2


def test_match_score_is_symmetric():
    first = make_template(42)
    second = rotate_and_translate(first)

    assert match_score(first, second) == pytest.approx(
        match_score(second, first),
        abs=1e-6,
    )


def test_empty_templates_score_zero():
    empty = make_template(42, count=0)
    nonempty = make_template(43)

    assert match_score(empty, nonempty) == 0.0
    assert match_score(nonempty, empty) == 0.0
    assert match_score(empty, empty) == 0.0


def test_eighty_by_eighty_match_completes_under_one_second():
    first = make_template(42)
    second = rotate_and_translate(first)

    started_at = time.perf_counter()
    score = match_score(first, second)
    elapsed = time.perf_counter() - started_at

    assert 0.0 <= score <= 1.0
    assert elapsed < 1.0

# backend/spikes/fingerprint/05_pairs_minutiae.py
from random import Random
from typing import Sequence

import numpy as np
from fingerprint_feature_extractor import MinutiaeFeature

from pair_metrics import print_summary


SEED = 42
PAIR_COUNT = 20
MINUTIAE_COUNT = 25
MATCH_TOLERANCE = 6.0
IMAGE_SIDE = 256
PointSet = Sequence[MinutiaeFeature]


def minutiae_score(first: PointSet, second: PointSet) -> float:
    if not first or not second:
        return 0.0

    points_a = np.asarray(
        [(float(feature.locY), float(feature.locX)) for feature in first],
        dtype=np.float64,
    )
    points_b = np.asarray(
        [(float(feature.locY), float(feature.locX)) for feature in second],
        dtype=np.float64,
    )
    aligned_b = points_b + points_a.mean(axis=0) - points_b.mean(axis=0)
    distances = np.linalg.norm(points_a[:, None, :] - aligned_b[None, :, :], axis=2)

    candidate_matches = sorted(
        (float(distances[row, col]), row, col)
        for row in range(len(points_a))
        for col in range(len(points_b))
        if distances[row, col] <= MATCH_TOLERANCE
    )
    used_a = set()
    used_b = set()
    for _, row, col in candidate_matches:
        if row not in used_a and col not in used_b:
            used_a.add(row)
            used_b.add(col)

    return len(used_a) / min(len(points_a), len(points_b))


def make_template(rng: Random) -> list[MinutiaeFeature]:
    points = set()
    while len(points) < MINUTIAE_COUNT:
        points.add((rng.randint(20, IMAGE_SIDE - 20), rng.randint(20, IMAGE_SIDE - 20)))
    return [
        MinutiaeFeature(row, col, [0.0], "Termination")
        for row, col in sorted(points)
    ]


def translated_template(
    template: PointSet,
    rng: Random,
) -> list[MinutiaeFeature]:
    delta_row = rng.randint(-8, 8)
    delta_col = rng.randint(-8, 8)
    translated = []
    for feature in template:
        row = int(feature.locX) + delta_row + rng.choice((-1, 0, 1))
        col = int(feature.locY) + delta_col + rng.choice((-1, 0, 1))
        translated.append(MinutiaeFeature(row, col, [0.0], "Termination"))
    return translated


def main() -> None:
    rng = Random(SEED)
    templates = [make_template(rng) for _ in range(PAIR_COUNT)]
    genuine_pairs = [
        (template, translated_template(template, rng))
        for template in templates
    ]
    impostor_pairs = [
        (templates[index], templates[(index + 1) % PAIR_COUNT])
        for index in range(PAIR_COUNT)
    ]

    genuine_scores = [minutiae_score(first, second) for first, second in genuine_pairs]
    impostor_scores = [minutiae_score(first, second) for first, second in impostor_pairs]

    print("Synthetic-only minutiae controls; not biometric performance results.")
    print("Prototype: centroid translation alignment, position-only greedy matches.")
    print_summary("Minutiae score", genuine_scores, impostor_scores)


if __name__ == "__main__":
    main()

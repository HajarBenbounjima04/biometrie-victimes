import math

import pytest

from app.biometrics.fusion import MinMaxNormalizer


def test_min_max_normalizer_maps_minimum_maximum_and_midpoint():
    normalizer = MinMaxNormalizer().fit([2.0, 4.0, 6.0])

    assert normalizer.transform(2.0) == 0.0
    assert normalizer.transform(6.0) == 1.0
    assert normalizer.transform(4.0) == 0.5


@pytest.mark.parametrize(("score", "expected"), [(-1.0, 0.0), (11.0, 1.0)])
def test_min_max_normalizer_clips_scores_outside_fitted_range(score, expected):
    normalizer = MinMaxNormalizer().fit([0.0, 10.0])

    assert normalizer.transform(score) == expected


def test_min_max_normalizer_rejects_degenerate_fit():
    with pytest.raises(ValueError, match="all scores are identical"):
        MinMaxNormalizer().fit([3.0, 3.0])


@pytest.mark.parametrize("invalid", [math.nan, math.inf, -math.inf])
def test_min_max_normalizer_rejects_non_finite_scores(invalid):
    with pytest.raises(ValueError, match="finite"):
        MinMaxNormalizer().fit([0.0, invalid])

    normalizer = MinMaxNormalizer().fit([0.0, 1.0])
    with pytest.raises(ValueError, match="finite"):
        normalizer.transform(invalid)


def test_min_max_normalizer_round_trips_bounds():
    normalizer = MinMaxNormalizer().fit([-2.0, 6.0])
    restored = MinMaxNormalizer.from_dict(normalizer.to_dict())

    assert restored.to_dict() == {"min": -2.0, "max": 6.0}
    assert restored.transform(2.0) == 0.5


def test_min_max_normalizer_handles_finite_scores_with_overflowing_range():
    normalizer = MinMaxNormalizer().fit([-1.7e308, 1.7e308])

    assert normalizer.transform(0.0) == 0.5


def test_min_max_normalizer_requires_fit_before_transform():
    with pytest.raises(RuntimeError, match="has not been fitted"):
        MinMaxNormalizer().transform(0.5)

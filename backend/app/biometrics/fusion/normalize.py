"""Min-max normalisation for development-set biometric scores."""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping


def _finite_score(value: object) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("score must be a finite number")
    try:
        score = float(value)
    except OverflowError as exc:
        raise ValueError("score must be a finite number") from exc
    if not math.isfinite(score):
        raise ValueError("score must be a finite number")
    return score


class MinMaxNormalizer:
    """Scale scores to [0, 1], fitting bounds from development scores only."""

    __slots__ = ("_minimum", "_maximum")

    def __init__(self) -> None:
        self._minimum: float | None = None
        self._maximum: float | None = None

    def fit(self, scores: Iterable[float]) -> MinMaxNormalizer:
        """Fit min/max using development-set scores and return this normalizer."""
        values = [_finite_score(score) for score in scores]
        if not values:
            raise ValueError("cannot fit min-max normalizer with no scores")

        minimum = min(values)
        maximum = max(values)
        if maximum == minimum:
            raise ValueError("cannot fit min-max normalizer: all scores are identical")

        self._minimum = minimum
        self._maximum = maximum
        return self

    def transform(self, x: float) -> float:
        """Normalize a score and clip values outside the fitted range."""
        score = _finite_score(x)
        minimum, maximum = self._fitted_bounds()
        if score <= minimum:
            return 0.0
        if score >= maximum:
            return 1.0

        score_range = maximum - minimum
        if math.isinf(score_range):
            normalized = (score / 2 - minimum / 2) / (maximum / 2 - minimum / 2)
        else:
            normalized = (score - minimum) / score_range
        return min(1.0, max(0.0, normalized))

    def to_dict(self) -> dict[str, float]:
        minimum, maximum = self._fitted_bounds()
        return {"min": minimum, "max": maximum}

    @classmethod
    def from_dict(cls, data: Mapping[str, object]) -> MinMaxNormalizer:
        if not isinstance(data, Mapping) or set(data) != {"min", "max"}:
            raise ValueError("normalizer data must contain only 'min' and 'max'")

        minimum = _finite_score(data["min"])
        maximum = _finite_score(data["max"])
        if maximum <= minimum:
            raise ValueError("normalizer max must be greater than min")

        normalizer = cls()
        normalizer._minimum = minimum
        normalizer._maximum = maximum
        return normalizer

    def _fitted_bounds(self) -> tuple[float, float]:
        if self._minimum is None or self._maximum is None:
            raise RuntimeError("min-max normalizer has not been fitted")
        return self._minimum, self._maximum

# backend/spikes/fingerprint/pair_metrics.py
from dataclasses import dataclass
from math import isfinite
from statistics import fmean
from typing import Sequence


@dataclass(frozen=True)
class PairScoreSummary:
    mean_genuine: float
    mean_impostor: float
    separated: bool
    auc: float


def summarize_scores(
    genuine_scores: Sequence[float],
    impostor_scores: Sequence[float],
) -> PairScoreSummary:
    if not genuine_scores or not impostor_scores:
        raise ValueError("Both genuine and impostor scores must be non-empty.")

    all_scores = (*genuine_scores, *impostor_scores)
    if any(not isfinite(score) or not 0.0 <= score <= 1.0 for score in all_scores):
        raise ValueError("Pair scores must be finite values in [0, 1].")

    auc = sum(
        1.0 if genuine > impostor else 0.5 if genuine == impostor else 0.0
        for genuine in genuine_scores
        for impostor in impostor_scores
    ) / (len(genuine_scores) * len(impostor_scores))
    mean_genuine = fmean(genuine_scores)
    mean_impostor = fmean(impostor_scores)

    return PairScoreSummary(
        mean_genuine=mean_genuine,
        mean_impostor=mean_impostor,
        separated=mean_genuine > mean_impostor,
        auc=auc,
    )


def print_summary(
    label: str,
    genuine_scores: Sequence[float],
    impostor_scores: Sequence[float],
) -> None:
    summary = summarize_scores(genuine_scores, impostor_scores)
    print(f"{label}:")
    print(f"  genuine-control pairs: {len(genuine_scores)}")
    print(f"  impostor-control pairs: {len(impostor_scores)}")
    print(f"  mean genuine-control score: {summary.mean_genuine:.4f}")
    print(f"  mean impostor-control score: {summary.mean_impostor:.4f}")
    print(f"  means separated: {summary.separated}")
    print(f"  pairwise AUC: {summary.auc:.4f}")

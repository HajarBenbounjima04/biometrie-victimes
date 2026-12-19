# backend/tests/biometrics/test_eval_metrics.py
"""Tests de métriques biométriques sur des scores connus."""

import importlib
import sys
from pathlib import Path

import numpy as np
import pytest

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
if str(REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(REPOSITORY_ROOT))

metrics = importlib.import_module("eval.metrics")
det_points = metrics.det_points
eer = metrics.eer
far_at_frr = metrics.far_at_frr
far_frr = metrics.far_frr
frr_at_far = metrics.frr_at_far
roc_points = metrics.roc_points
roc_auc = metrics.roc_auc


def test_eer_is_zero_with_perfectly_separated_scores() -> None:
    assert eer([0.8, 0.9], [0.1, 0.2]) == pytest.approx(0.0)


def test_eer_is_half_for_identical_distributions() -> None:
    scores = [0.1, 0.4, 0.8]
    assert eer(scores, scores) == pytest.approx(0.5)


def test_far_frr_use_high_score_acceptance_and_include_equal_threshold() -> None:
    far, frr = far_frr(
        genuine=[0.6, 0.8],
        impostor=[0.4, 0.7],
        thresholds=[0.5, 0.65, 0.75],
    )

    assert far == pytest.approx([0.5, 0.5, 0.0])
    assert frr == pytest.approx([0.0, 0.5, 0.5])


def test_extreme_thresholds_produce_endpoint_rates() -> None:
    far, frr = far_frr(
        genuine=[0.2, 0.8],
        impostor=[0.1, 0.9],
        thresholds=[-np.inf, np.inf],
    )

    assert far == pytest.approx([1.0, 0.0])
    assert frr == pytest.approx([0.0, 1.0])


def test_roc_and_det_points_start_and_end_at_expected_endpoints() -> None:
    genuine = [0.6, 0.8]
    impostor = [0.4, 0.7]

    roc_far, true_positive_rate = roc_points(genuine, impostor)
    det_far, det_frr = det_points(genuine, impostor)

    assert roc_far[0] == pytest.approx(0.0)
    assert roc_far[-1] == pytest.approx(1.0)
    assert true_positive_rate[0] == pytest.approx(0.0)
    assert true_positive_rate[-1] == pytest.approx(1.0)
    assert det_far == pytest.approx(roc_far)
    assert det_frr[0] == pytest.approx(1.0)
    assert det_frr[-1] == pytest.approx(0.0)


def test_auc_rewards_separation_and_handles_ties() -> None:
    assert roc_auc([0.8, 0.9], [0.1, 0.2]) == pytest.approx(1.0)
    assert roc_auc([0.5, 0.5], [0.5, 0.5]) == pytest.approx(0.5)
    assert roc_auc([0.7, 0.4], [0.7, 0.2]) == pytest.approx(0.625)


def test_rates_at_target_operating_points_interpolate_plateau_conservatively() -> None:
    genuine = [0.6, 0.8]
    impostor = [0.4, 0.7]

    assert far_at_frr(genuine, impostor, target_frr=0.5) == pytest.approx(0.0)
    assert frr_at_far(genuine, impostor, target_far=0.5) == pytest.approx(0.0)


@pytest.mark.parametrize(
    ("genuine", "impostor", "thresholds"),
    [
        ([], [0.1], [0.0]),
        ([0.1], [], [0.0]),
        ([np.nan], [0.1], [0.0]),
        ([0.1], [0.2], [np.nan]),
    ],
)
def test_rejects_empty_or_non_finite_scores_and_thresholds(
    genuine: list[float],
    impostor: list[float],
    thresholds: list[float],
) -> None:
    with pytest.raises(ValueError):
        far_frr(genuine, impostor, thresholds)

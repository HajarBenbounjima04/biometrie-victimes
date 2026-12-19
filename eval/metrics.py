# eval/metrics.py
"""Métriques de vérification biométrique avec score élevé = plus similaire."""

from __future__ import annotations

from collections.abc import Iterable

import numpy as np


def _scores(values: Iterable[float], name: str) -> np.ndarray:
    try:
        result = np.asarray(list(values), dtype=np.float64)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} doit contenir des scores numériques.") from exc
    if result.ndim != 1 or result.size == 0:
        raise ValueError(f"{name} doit être une séquence non vide de scores.")
    if not np.all(np.isfinite(result)):
        raise ValueError(f"{name} ne peut pas contenir de valeurs non finies.")
    return result


def _thresholds(values: Iterable[float]) -> np.ndarray:
    try:
        result = np.asarray(list(values), dtype=np.float64)
    except (TypeError, ValueError) as exc:
        raise ValueError("thresholds doit contenir des valeurs numériques.") from exc
    if result.ndim != 1 or result.size == 0:
        raise ValueError("thresholds doit être une séquence non vide.")
    if np.any(np.isnan(result)):
        raise ValueError("thresholds ne peut pas contenir de valeur NaN.")
    return result


def _operating_thresholds(genuine: np.ndarray, impostor: np.ndarray) -> np.ndarray:
    unique_scores = np.unique(np.concatenate((genuine, impostor)))
    return np.concatenate(([-np.inf], unique_scores, [np.inf]))


def far_frr(
    genuine: Iterable[float],
    impostor: Iterable[float],
    thresholds: Iterable[float],
) -> tuple[np.ndarray, np.ndarray]:
    """Retourne (FAR, FRR) par seuil, en conservant l'ordre fourni.

    Un score égal au seuil est accepté : FAR = P(impostor >= seuil),
    FRR = P(genuine < seuil).
    """
    genuine_scores = np.sort(_scores(genuine, "genuine"))
    impostor_scores = np.sort(_scores(impostor, "impostor"))
    threshold_values = _thresholds(thresholds)

    false_accept_rate = (
        impostor_scores.size
        - np.searchsorted(impostor_scores, threshold_values, side="left")
    ) / impostor_scores.size
    false_reject_rate = (
        np.searchsorted(genuine_scores, threshold_values, side="left")
        / genuine_scores.size
    )
    return false_accept_rate, false_reject_rate


def eer(genuine: Iterable[float], impostor: Iterable[float]) -> float:
    """Calcule l'EER par interpolation linéaire au croisement FAR/FRR."""
    genuine_scores = _scores(genuine, "genuine")
    impostor_scores = _scores(impostor, "impostor")
    thresholds = _operating_thresholds(genuine_scores, impostor_scores)
    far, frr = far_frr(genuine_scores, impostor_scores, thresholds)
    difference = far - frr

    for index, value in enumerate(difference):
        if value == 0.0:
            return float((far[index] + frr[index]) / 2.0)
        if index + 1 == difference.size:
            break
        next_value = difference[index + 1]
        if value > 0.0 and next_value < 0.0:
            fraction = value / (value - next_value)
            far_at_crossing = far[index] + fraction * (far[index + 1] - far[index])
            frr_at_crossing = frr[index] + fraction * (frr[index + 1] - frr[index])
            return float((far_at_crossing + frr_at_crossing) / 2.0)

    raise RuntimeError("FAR and FRR did not cross within their operating thresholds.")


def roc_auc(genuine: Iterable[float], impostor: Iterable[float]) -> float:
    """Aire sous la courbe ROC, avec demi-crédit pour les ex æquo."""
    genuine_scores = _scores(genuine, "genuine")
    impostor_scores = _scores(impostor, "impostor")
    genuine_count = genuine_scores.size
    impostor_count = impostor_scores.size
    differences = (
        genuine_scores[:, None] > impostor_scores[None, :]
    ).sum(dtype=np.float64) + 0.5 * (
        genuine_scores[:, None] == impostor_scores[None, :]
    ).sum(dtype=np.float64)
    return float(differences / (genuine_count * impostor_count))


def roc_points(
    genuine: Iterable[float], impostor: Iterable[float]
) -> tuple[np.ndarray, np.ndarray]:
    """Retourne les points ROC (FAR croissant, taux de vrais positifs)."""
    genuine_scores = _scores(genuine, "genuine")
    impostor_scores = _scores(impostor, "impostor")
    thresholds = _operating_thresholds(genuine_scores, impostor_scores)
    far, frr = far_frr(genuine_scores, impostor_scores, thresholds)
    return far[::-1].copy(), (1.0 - frr[::-1]).copy()


def det_points(
    genuine: Iterable[float], impostor: Iterable[float]
) -> tuple[np.ndarray, np.ndarray]:
    """Retourne les points DET (FAR croissant, FRR correspondant)."""
    genuine_scores = _scores(genuine, "genuine")
    impostor_scores = _scores(impostor, "impostor")
    thresholds = _operating_thresholds(genuine_scores, impostor_scores)
    far, frr = far_frr(genuine_scores, impostor_scores, thresholds)
    return far[::-1].copy(), frr[::-1].copy()


def _validate_target(target: float, name: str) -> float:
    try:
        value = float(target)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} doit être un nombre entre 0 et 1.") from exc
    if not np.isfinite(value) or not 0.0 <= value <= 1.0:
        raise ValueError(f"{name} doit être un nombre entre 0 et 1.")
    return value


def far_at_frr(
    genuine: Iterable[float], impostor: Iterable[float], target_frr: float
) -> float:
    """Interpole la FAR au FRR demandé (FAR minimale si le FRR est en plateau)."""
    target = _validate_target(target_frr, "target_frr")
    genuine_scores = _scores(genuine, "genuine")
    impostor_scores = _scores(impostor, "impostor")
    thresholds = _operating_thresholds(genuine_scores, impostor_scores)
    far, frr = far_frr(genuine_scores, impostor_scores, thresholds)
    return float(np.interp(target, frr, far))


def frr_at_far(
    genuine: Iterable[float], impostor: Iterable[float], target_far: float
) -> float:
    """Interpole la FRR au FAR demandé (FRR minimale si le FAR est en plateau)."""
    target = _validate_target(target_far, "target_far")
    genuine_scores = _scores(genuine, "genuine")
    impostor_scores = _scores(impostor, "impostor")
    thresholds = _operating_thresholds(genuine_scores, impostor_scores)
    far, frr = far_frr(genuine_scores, impostor_scores, thresholds)
    return float(np.interp(target, far[::-1], frr[::-1]))

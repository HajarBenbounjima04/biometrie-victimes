# backend/app/biometrics/face/matcher.py
"""Comparaison 1:1 et 1:N par similarité cosinus (scores dans [-1, 1])."""

from collections.abc import Sequence

import numpy as np

from .template import FaceTemplate


def compare(a: FaceTemplate, b: FaceTemplate) -> float:
    """Score 1:1. Les gabarits sont déjà normalisés : produit scalaire = cosinus."""
    score = float(np.dot(a.embedding.astype(np.float64), b.embedding.astype(np.float64)))
    return float(np.clip(score, -1.0, 1.0))


def compare_many(probe: FaceTemplate, gallery: Sequence[FaceTemplate]) -> list[float]:
    """Scores 1:N dans l'ordre de ``gallery`` (calcul vectorisé). Galerie vide -> []."""
    if len(gallery) == 0:
        return []
    matrix = np.stack([g.embedding for g in gallery]).astype(np.float64)
    scores = matrix @ probe.embedding.astype(np.float64)
    return [float(s) for s in np.clip(scores, -1.0, 1.0)]

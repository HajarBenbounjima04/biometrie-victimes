# eval/test_config.py
"""Tests unitaires pour la configuration de l'evaluation T18."""

from __future__ import annotations

import sys
from pathlib import Path

EVAL_DIR = Path(__file__).resolve().parent
if str(EVAL_DIR) not in sys.path:
    sys.path.insert(0, str(EVAL_DIR))

import config as eval_config


def test_paths_are_inside_eval_directory() -> None:
    assert eval_config.CACHE_DIR.is_relative_to(EVAL_DIR)
    assert eval_config.RESULTS_DIR.is_relative_to(EVAL_DIR)
    assert eval_config.CACHE_DIR == EVAL_DIR / "cache"
    assert eval_config.RESULTS_DIR == EVAL_DIR / "results"


def test_evaluation_parameters_are_positive() -> None:
    assert eval_config.SEED == 42
    assert 0.0 <= eval_config.FAR_TARGET <= 1.0
    assert 0.0 <= eval_config.FRR_TARGET <= 1.0
    assert eval_config.MAX_IMPOSTOR_PAIRS > 0

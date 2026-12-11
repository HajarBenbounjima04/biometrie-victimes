# backend/tests/biometrics/test_tune_fusion.py
"""Tests synthétiques du réglage dev-only des poids de fusion."""

import csv
import importlib
import json
import sys
from pathlib import Path

import pytest

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
if str(REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(REPOSITORY_ROOT))

tune_fusion = importlib.import_module("eval.tune_fusion").tune_fusion


def _write_scores(path: Path) -> Path:
    genuine_face = [0.9, 0.8, 0.85, 0.95]
    impostor_face = [0.1, 0.2, 0.15, 0.25]
    genuine_fingerprint = [0.1, 0.2, 0.15, 0.25]
    impostor_fingerprint = [0.75, 0.8, 0.9, 0.85]

    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as scores_file:
        writer = csv.DictWriter(
            scores_file,
            fieldnames=["label", "face_score", "fp_score"],
        )
        writer.writeheader()
        for label, face_scores, fingerprint_scores in (
            ("genuine", genuine_face, genuine_fingerprint),
            ("impostor", impostor_face, impostor_fingerprint),
        ):
            writer.writerows(
                {
                    "label": label,
                    "face_score": face_score,
                    "fp_score": fingerprint_score,
                }
                for face_score, fingerprint_score in zip(
                    face_scores, fingerprint_scores, strict=True
                )
            )
    return path


def test_tuning_favors_better_face_modality_and_writes_valid_config(
    tmp_path: Path,
) -> None:
    scores_path = _write_scores(tmp_path / "scores_dev.csv")
    sweep_path = tmp_path / "results" / "fusion_sweep.csv"
    config_path = tmp_path / "backend" / "config" / "fusion.json"

    result = tune_fusion(
        "dev",
        scores_path=scores_path,
        sweep_path=sweep_path,
        config_path=config_path,
        seed=42,
    )

    assert result.face_weight > 0.5
    assert result.fingerprint_weight == pytest.approx(1.0 - result.face_weight)
    assert result.eer == pytest.approx(0.0)
    assert result.dev_size == 8

    with sweep_path.open(encoding="utf-8", newline="") as sweep_file:
        sweep = list(csv.DictReader(sweep_file))
    assert len(sweep) == 21
    assert [float(row["face_weight"]) for row in sweep] == pytest.approx(
        [step / 20 for step in range(21)]
    )

    config = json.loads(config_path.read_text(encoding="utf-8"))
    assert config["provisional"] is False
    assert config["weights"]["face"] == pytest.approx(result.face_weight)
    assert config["weights"]["fingerprint"] == pytest.approx(
        result.fingerprint_weight
    )
    assert config["tuning"]["seed"] == 42
    assert config["tuning"]["dev_size"] == 8
    assert len(config["tuning"]["date"]) == 10


def test_tuning_refuses_non_dev_split(tmp_path: Path) -> None:
    with pytest.raises(AssertionError, match="restricted to the dev split"):
        tune_fusion(
            "test",
            scores_path=tmp_path / "missing.csv",
            sweep_path=tmp_path / "sweep.csv",
            config_path=tmp_path / "fusion.json",
        )

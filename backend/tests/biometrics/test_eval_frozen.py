"""Tests synthétiques de l'évaluation TEST figée."""

from __future__ import annotations

import csv
import importlib
import json
import sys
from pathlib import Path

import pytest

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
if str(REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(REPOSITORY_ROOT))

test_evaluation = importlib.import_module("eval.test_evaluation")
evaluate_test_metrics = test_evaluation.evaluate_test_metrics
load_test_scores = test_evaluation.load_test_scores


def _write_rows(path: Path, rows: list[dict[str, object]]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as scores_file:
        writer = csv.DictWriter(
            scores_file,
            fieldnames=[
                "subject_a",
                "sample_a",
                "subject_b",
                "sample_b",
                "label",
                "face_score",
                "fp_score",
            ],
        )
        writer.writeheader()
        writer.writerows(rows)
    return path


def _synthetic_rows() -> list[dict[str, object]]:
    return [
        {
            "subject_a": "SUBJ_001",
            "sample_a": "SAMPLE_0001",
            "subject_b": "SUBJ_001",
            "sample_b": "SAMPLE_0002",
            "label": "genuine",
            "face_score": 0.9,
            "fp_score": 0.9,
        },
        {
            "subject_a": "SUBJ_001",
            "sample_a": "SAMPLE_0001",
            "subject_b": "SUBJ_002",
            "sample_b": "SAMPLE_0001",
            "label": "impostor",
            "face_score": 0.0,
            "fp_score": 0.0,
        },
    ]


def test_test_metrics_are_computed_on_frozen_parameters_without_raw_ids(
    tmp_path: Path,
) -> None:
    scores_path = _write_rows(tmp_path / "scores_test.csv", _synthetic_rows())
    output_path = tmp_path / "metrics_test.json"

    result = evaluate_test_metrics(
        scores_path,
        output_path=output_path,
        far_target=1.0 / 67.0,
    )

    assert result["split"] == "test"
    assert result["frozen"] is True
    assert result["thresholds_provisional"] is False
    assert result["thresholds_version"] == "dev-calibrated-2026-12-18"
    assert result["genuine_pairs"] == 1
    assert result["impostor_pairs"] == 1
    for modality in ("face", "fingerprint", "fusion"):
        assert result["modalities"][modality]["eer"] == pytest.approx(0.0)
        assert result["modalities"][modality]["auc"] == pytest.approx(1.0)
        assert result["modalities"][modality]["far_at_t_high"] == pytest.approx(0.0)
        assert result["modalities"][modality]["frr_at_t_high"] == pytest.approx(0.0)
    assert json.loads(output_path.read_text(encoding="utf-8")) == result
    assert "SUBJ_" not in output_path.read_text(encoding="utf-8")


@pytest.mark.parametrize(
    ("filename", "rows", "error"),
    [
        ("scores_dev.csv", _synthetic_rows(), "canonique scores_test.csv"),
        (
            "scores_test.csv",
            [
                {
                    **_synthetic_rows()[0],
                    "label": "impostor",
                }
            ],
            "Label incohérent",
        ),
        ("scores_test.csv", [_synthetic_rows()[0]], "paires genuines et imposteurs"),
        (
            "scores_test.csv",
            [{**_synthetic_rows()[0], "fp_score": 1.5}],
            "hors limites",
        ),
    ],
)
def test_test_score_loader_rejects_invalid_inputs(
    tmp_path: Path,
    filename: str,
    rows: list[dict[str, object]],
    error: str,
) -> None:
    scores_path = _write_rows(tmp_path / filename, rows)

    with pytest.raises(ValueError, match=error):
        load_test_scores(scores_path)


def test_test_metrics_refuse_configuration_outside_freeze(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    scores_path = _write_rows(tmp_path / "scores_test.csv", _synthetic_rows())

    def reject_freeze(*args: object, **kwargs: object) -> object:
        raise ValueError("Configuration de fusion modifiée après le gel T21.1")

    monkeypatch.setattr(test_evaluation, "validate_frozen_configs", reject_freeze)

    with pytest.raises(ValueError, match="modifiée après le gel"):
        evaluate_test_metrics(scores_path, output_path=tmp_path / "metrics.json")

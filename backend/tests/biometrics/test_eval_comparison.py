"""Tests synthétiques de la comparaison des modalités sur TEST."""

from __future__ import annotations

import csv
import importlib
import sys
from itertools import combinations
from pathlib import Path

import pytest

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
if str(REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(REPOSITORY_ROOT))

comparison = importlib.import_module("eval.compare_modalities")
compare_modalities = comparison.compare_modalities


def _write_scores(path: Path, rows: list[dict[str, object]]) -> Path:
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


def _perfect_rows(subject_count: int = 4) -> list[dict[str, object]]:
    samples = [
        (f"SUBJ_{subject_index:03d}", f"SAMPLE_{sample_index:04d}")
        for subject_index in range(1, subject_count + 1)
        for sample_index in range(1, 3)
    ]
    rows = []
    for (subject_a, sample_a), (subject_b, sample_b) in combinations(samples, 2):
        genuine = subject_a == subject_b
        rows.append(
            {
                "subject_a": subject_a,
                "sample_a": sample_a,
                "subject_b": subject_b,
                "sample_b": sample_b,
                "label": "genuine" if genuine else "impostor",
                "face_score": 0.7 if genuine else -0.1,
                "fp_score": 0.04 if genuine else 0.01,
            }
        )
    return rows


def _one_genuine_subject_rows() -> list[dict[str, object]]:
    rows = []
    for first, second in combinations((1, 2, 3), 2):
        rows.append(
            {
                "subject_a": "SUBJ_001",
                "sample_a": f"SAMPLE_{first:04d}",
                "subject_b": "SUBJ_001",
                "sample_b": f"SAMPLE_{second:04d}",
                "label": "genuine",
                "face_score": 0.7,
                "fp_score": 0.04,
            }
        )
    for index in (1, 2, 3):
        rows.append(
            {
                "subject_a": "SUBJ_001",
                "sample_a": f"SAMPLE_{index:04d}",
                "subject_b": "SUBJ_002",
                "sample_b": "SAMPLE_0001",
                "label": "impostor",
                "face_score": -0.1,
                "fp_score": 0.01,
            }
        )
    return rows


def test_compare_modalities_writes_csv_markdown_and_overlay_figures(
    tmp_path: Path,
) -> None:
    scores_path = _write_scores(tmp_path / "scores_test.csv", _perfect_rows())
    output_dir = tmp_path / "out"
    figures_dir = output_dir / "figures"

    result = compare_modalities(
        scores_path,
        output_dir=output_dir,
        figures_dir=figures_dir,
        bootstrap_draws=200,
        seed=42,
        far_target=1.0 / 67.0,
        validate_freeze=False,
    )

    assert result["scores"] == {
        "sample_count": 8,
        "genuine_pairs": 4,
        "impostor_pairs": 24,
    }
    assert result["bootstrap"]["valid_replicates"] >= 180
    assert result["bootstrap"]["ci_available"] is True
    assert result["fusion_improves_eer_over_best_single"] is False
    for name in ("comparison.csv", "comparison.md"):
        assert (output_dir / name).is_file()
    for name in ("comparison_roc.png", "comparison_det.png"):
        assert (figures_dir / name).stat().st_size > 1_000

    with (output_dir / "comparison.csv").open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    assert [row["modality"] for row in rows] == ["face", "fingerprint", "fusion"]
    assert {row["eer"] for row in rows} == {"0.0"}
    assert {row["auc"] for row in rows} == {"1.0"}
    assert rows[2]["eer_gain_vs_face"] == ""
    assert rows[2]["eer_gain_vs_fingerprint"] == ""
    for row in rows:
        assert row["eer_ci_low"] != ""
        assert row["eer_ci_high"] != ""
        assert float(row["eer_ci_low"]) <= float(row["eer"])
        assert float(row["eer"]) <= float(row["eer_ci_high"])
    markdown = (output_dir / "comparison.md").read_text(encoding="utf-8")
    assert "Intervalles de confiance" in markdown
    assert "SUBJ_" not in markdown
    saved_text = (output_dir / "comparison.csv").read_text(encoding="utf-8")
    assert "SUBJ_" not in saved_text
    saved_bytes = (output_dir / "comparison.csv").read_bytes()
    assert b"\r\n" not in saved_bytes
    assert saved_bytes.endswith(b"\n")


def test_compare_modalities_flags_insufficient_subjects_without_fake_ci(
    tmp_path: Path,
) -> None:
    scores_path = _write_scores(
        tmp_path / "scores_test.csv", _one_genuine_subject_rows()
    )
    output_dir = tmp_path / "out"

    result = compare_modalities(
        scores_path,
        output_dir=output_dir,
        figures_dir=output_dir / "figures",
        bootstrap_draws=200,
        seed=42,
        far_target=1.0 / 67.0,
        validate_freeze=False,
    )

    bootstrap = result["bootstrap"]
    assert bootstrap["subject_count"] == 2
    assert bootstrap["genuine_subject_count"] == 1
    assert bootstrap["ci_available"] is False
    assert "Un seul sujet" in bootstrap["reason"]
    assert bootstrap["undefined_replicates"] > 0

    with (output_dir / "comparison.csv").open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    for row in rows:
        assert row["eer_ci_low"] == ""
        assert row["eer_ci_high"] == ""
        assert row["auc_ci_low"] == ""
    markdown = (output_dir / "comparison.md").read_text(encoding="utf-8")
    assert "Intervalles de confiance non rapportés" in markdown
    assert "N/A" in markdown


def test_compare_modalities_is_deterministic_for_fixed_seed(tmp_path: Path) -> None:
    scores_path = _write_scores(tmp_path / "scores_test.csv", _perfect_rows())
    first_dir = tmp_path / "first"
    second_dir = tmp_path / "second"
    kwargs = {
        "bootstrap_draws": 50,
        "seed": 42,
        "far_target": 1.0 / 67.0,
        "validate_freeze": False,
    }

    compare_modalities(
        scores_path,
        output_dir=first_dir,
        figures_dir=first_dir / "figures",
        **kwargs,
    )
    compare_modalities(
        scores_path,
        output_dir=second_dir,
        figures_dir=second_dir / "figures",
        **kwargs,
    )

    for name in ("comparison.csv", "comparison.md"):
        assert (first_dir / name).read_bytes() == (second_dir / name).read_bytes()
    for name in ("comparison_roc.png", "comparison_det.png"):
        assert (first_dir / "figures" / name).read_bytes() == (
            second_dir / "figures" / name
        ).read_bytes()


def test_compare_modalities_rejects_invalid_bootstrap_draws(tmp_path: Path) -> None:
    scores_path = _write_scores(tmp_path / "scores_test.csv", _perfect_rows())
    with pytest.raises(ValueError, match="bootstrap_draws"):
        compare_modalities(
            scores_path,
            output_dir=tmp_path / "out",
            figures_dir=tmp_path / "out" / "figures",
            bootstrap_draws=0,
            far_target=1.0 / 67.0,
            validate_freeze=False,
        )


def test_relative_eer_reduction_handles_zero_reference() -> None:
    assert comparison._relative_eer_reduction(0.25, 0.0) == pytest.approx(1.0)
    assert comparison._relative_eer_reduction(0.25, 0.25) == pytest.approx(0.0)
    assert comparison._relative_eer_reduction(0.0, 0.0) is None
    assert comparison._relative_eer_reduction(0.25, 0.5) == pytest.approx(-1.0)

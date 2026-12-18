"""Tests synthétiques du calibrage dev-only des seuils."""

import csv
import importlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
if str(REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(REPOSITORY_ROOT))

calibrator = importlib.import_module("eval.calibrate_thresholds")
calibrate_thresholds = calibrator.calibrate_thresholds


def _write_scores(path: Path, rows: list[dict[str, object]]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as scores_file:
        writer = csv.DictWriter(
            scores_file,
            fieldnames=["label", "face_score", "fp_score"],
        )
        writer.writeheader()
        writer.writerows(rows)
    return path


def _write_initial_thresholds(path: Path) -> Path:
    source = REPOSITORY_ROOT / "backend" / "config" / "thresholds.json"
    path.write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
    return path


def _separated_rows() -> list[dict[str, object]]:
    return [
        {"label": "genuine", "face_score": 0.9, "fp_score": 0.9},
        {"label": "genuine", "face_score": 0.8, "fp_score": 0.8},
        {"label": "impostor", "face_score": 0.2, "fp_score": 0.2},
        {"label": "impostor", "face_score": 0.1, "fp_score": 0.1},
    ]


def test_calibration_respects_rates_and_writes_t14_compatible_config(
    tmp_path: Path,
) -> None:
    scores_path = _write_scores(tmp_path / "scores_dev.csv", _separated_rows())
    thresholds_path = _write_initial_thresholds(tmp_path / "thresholds.json")
    metadata_path = tmp_path / "threshold_calibration.json"

    result = calibrate_thresholds(
        "dev",
        scores_path=scores_path,
        thresholds_path=thresholds_path,
        metadata_path=metadata_path,
        far_target=0.4,
        frr_target=0.5,
        seed=17,
    )

    from app.biometrics.fusion import fuse_scores

    genuine = [
        fuse_scores(0.9, 0.9).score,
        fuse_scores(0.8, 0.8).score,
    ]
    impostor = [
        fuse_scores(0.2, 0.2).score,
        fuse_scores(0.1, 0.1).score,
    ]
    far, _ = calibrator.far_frr(genuine, impostor, [result.t_high])
    _, frr = calibrator.far_frr(genuine, impostor, [result.t_low])

    assert result.far_target_effective == pytest.approx(0.5)
    assert float(far[0]) <= result.far_target_effective
    assert float(frr[0]) <= result.frr_target
    assert result.dev_size == 4
    assert result.genuine_pairs == 2
    assert result.impostor_pairs == 2

    from app.decision.thresholds import load_thresholds

    thresholds = load_thresholds(thresholds_path)
    assert thresholds.t_low == result.t_low
    assert thresholds.t_high == result.t_high
    assert thresholds.delta == pytest.approx(0.05)
    assert thresholds.single_modality_bump == pytest.approx(0.1)
    assert thresholds.provisional is False
    assert set(json.loads(thresholds_path.read_text(encoding="utf-8"))) == {
        "t_low",
        "t_high",
        "delta",
        "single_modality_bump",
        "version",
        "provisional",
    }

    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    assert metadata["far_target_requested"] == pytest.approx(0.4)
    assert metadata["far_target_effective"] == pytest.approx(0.5)
    assert metadata["far_target_adjusted"] is True
    assert metadata["frr_target"] == pytest.approx(0.5)
    assert metadata["seed"] == 17
    assert metadata["dev_size"] == 4
    assert metadata["delta_provisional"] is False
    assert metadata["provisional"] is False


def test_calibration_refuses_non_dev_split_with_optimized_python() -> None:
    script = (
        f"import sys; sys.path.insert(0, {str(REPOSITORY_ROOT)!r}); "
        "from eval.calibrate_thresholds import calibrate_thresholds; "
        "calibrate_thresholds('test')"
    )
    result = subprocess.run(
        [sys.executable, "-O", "-c", script],
        cwd=REPOSITORY_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode != 0
    assert "restricted to the dev split" in result.stderr


def test_calibration_requires_canonical_dev_scores_filename(
    tmp_path: Path,
) -> None:
    scores_path = _write_scores(tmp_path / "scores_test.csv", _separated_rows())
    thresholds_path = _write_initial_thresholds(tmp_path / "thresholds.json")

    with pytest.raises(ValueError, match="scores_dev.csv"):
        calibrate_thresholds(
            "dev",
            scores_path=scores_path,
            thresholds_path=thresholds_path,
            metadata_path=tmp_path / "metadata.json",
        )


@pytest.mark.parametrize(
    ("rows", "error"),
    [
        ([], "paires genuines et imposteurs"),
        (
            [{"label": "impostor", "face_score": 0.2, "fp_score": 0.2}],
            "paires genuines et imposteurs",
        ),
        (
            [
                {"label": "genuine", "face_score": "nan", "fp_score": 0.8},
                {"label": "impostor", "face_score": 0.2, "fp_score": 0.2},
            ],
            "hors limites",
        ),
        (
            [
                {"label": "genuine", "face_score": 1.1, "fp_score": 0.8},
                {"label": "impostor", "face_score": 0.2, "fp_score": 0.2},
            ],
            "hors limites",
        ),
    ],
)
def test_calibration_rejects_empty_or_invalid_scores(
    tmp_path: Path,
    rows: list[dict[str, object]],
    error: str,
) -> None:
    scores_path = _write_scores(tmp_path / "scores_dev.csv", rows)
    thresholds_path = _write_initial_thresholds(tmp_path / "thresholds.json")

    with pytest.raises(ValueError, match=error):
        calibrate_thresholds(
            "dev",
            scores_path=scores_path,
            thresholds_path=thresholds_path,
            metadata_path=tmp_path / "metadata.json",
        )

    assert not (tmp_path / "metadata.json").exists()


@pytest.mark.parametrize(
    ("far_target", "frr_target"),
    [(-0.1, 0.5), (1.1, 0.5), (0.5, float("nan")), (0.5, float("inf"))],
)
def test_calibration_rejects_invalid_targets(
    tmp_path: Path,
    far_target: float,
    frr_target: float,
) -> None:
    scores_path = _write_scores(tmp_path / "scores_dev.csv", _separated_rows())
    thresholds_path = _write_initial_thresholds(tmp_path / "thresholds.json")

    with pytest.raises(ValueError):
        calibrate_thresholds(
            "dev",
            scores_path=scores_path,
            thresholds_path=thresholds_path,
            metadata_path=tmp_path / "metadata.json",
            far_target=far_target,
            frr_target=frr_target,
        )

    assert not (tmp_path / "metadata.json").exists()


def test_calibration_fails_when_no_ordered_threshold_pair_exists(
    tmp_path: Path,
) -> None:
    scores_path = _write_scores(tmp_path / "scores_dev.csv", _separated_rows())
    thresholds_path = _write_initial_thresholds(tmp_path / "thresholds.json")

    with pytest.raises(ValueError, match="t_low < t_high"):
        calibrate_thresholds(
            "dev",
            scores_path=scores_path,
            thresholds_path=thresholds_path,
            metadata_path=tmp_path / "metadata.json",
            far_target=1.0,
            frr_target=1.0,
        )

    assert not (tmp_path / "metadata.json").exists()

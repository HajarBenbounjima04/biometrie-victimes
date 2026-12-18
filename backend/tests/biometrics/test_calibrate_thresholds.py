"""Tests synthétiques du calibrage dev-only des seuils."""

import csv
import importlib
import json
import math
import subprocess
import sys
from pathlib import Path

import pytest

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
if str(REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(REPOSITORY_ROOT))

calibrator = importlib.import_module("eval.calibrate_thresholds")
calibrate_thresholds = calibrator.calibrate_thresholds
fusion_package = importlib.import_module("app.biometrics.fusion")
fusion_module = importlib.import_module("app.biometrics.fusion.fuse")
normalize_module = importlib.import_module("app.biometrics.fusion.normalize")
FusionConfig = fusion_package.FusionConfig
MinMaxNormalizer = normalize_module.MinMaxNormalizer

INITIAL_THRESHOLDS = {
    "t_low": 0.4,
    "t_high": 0.75,
    "delta": 0.05,
    "single_modality_bump": 0.1,
    "version": "test-initial-v1",
    "provisional": True,
}


@pytest.fixture(autouse=True)
def _synthetic_fusion_config(monkeypatch):
    """Isole les scores synthétiques des bornes calibrées sur DEV."""
    config = FusionConfig.model_validate(
        {
            "weights": {"face": 0.5, "fingerprint": 0.5},
            "face_min": -1.0,
            "face_max": 1.0,
            "fp_min": 0.0,
            "fp_max": 1.0,
            "version": "test-v1",
            "provisional": True,
        }
    )
    monkeypatch.setattr(fusion_module, "_CONFIG", config)
    monkeypatch.setattr(
        fusion_module,
        "_FACE_NORMALIZER",
        MinMaxNormalizer.from_dict({"min": -1.0, "max": 1.0}),
    )
    monkeypatch.setattr(
        fusion_module,
        "_FINGERPRINT_NORMALIZER",
        MinMaxNormalizer.from_dict({"min": 0.0, "max": 1.0}),
    )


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
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(INITIAL_THRESHOLDS, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return path


def _rows(
    genuine_scores: list[float],
    impostor_scores: list[float],
) -> list[dict[str, object]]:
    return [
        {"label": "genuine", "face_score": score, "fp_score": score}
        for score in genuine_scores
    ] + [
        {"label": "impostor", "face_score": score, "fp_score": score}
        for score in impostor_scores
    ]


def _separated_rows() -> list[dict[str, object]]:
    return _rows([0.9, 0.8], [0.2, 0.1])


def _fused_diagonal(score: float) -> float:
    return calibrator.fuse_scores(score, score).score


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

    genuine = [_fused_diagonal(0.9), _fused_diagonal(0.8)]
    impostor = [_fused_diagonal(0.2), _fused_diagonal(0.1)]
    far, _ = calibrator.far_frr(genuine, impostor, [result.t_high])
    _, frr = calibrator.far_frr(genuine, impostor, [result.t_low])

    assert 0.0 <= result.t_low < result.t_high <= 1.0
    assert result.far_target_requested == pytest.approx(0.4)
    assert result.far_target_effective == pytest.approx(0.5)
    assert result.frr_target == pytest.approx(0.5)
    assert result.frr_target_effective == pytest.approx(0.5)
    assert float(far[0]) <= result.far_target_effective
    assert float(frr[0]) <= result.frr_target_effective
    assert result.dev_size == 4
    assert result.genuine_pairs == 2
    assert result.impostor_pairs == 2
    assert result.delta == pytest.approx(0.05)
    assert result.thresholds_version.startswith("dev-calibrated-")
    assert result.thresholds_path == thresholds_path
    assert result.metadata_path == metadata_path

    from app.decision.thresholds import load_thresholds

    thresholds = load_thresholds(thresholds_path)
    assert thresholds.t_low == result.t_low
    assert thresholds.t_high == result.t_high
    assert thresholds.delta == pytest.approx(0.05)
    assert thresholds.single_modality_bump == pytest.approx(0.1)
    assert thresholds.version == result.thresholds_version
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
    assert metadata["date"] == result.thresholds_version.removeprefix(
        "dev-calibrated-"
    )
    assert metadata["seed"] == 17
    assert metadata["split"] == "dev"
    assert metadata["dev_only"] is True
    assert metadata["thresholds_version"] == thresholds.version
    assert metadata["far_target_requested"] == pytest.approx(0.4)
    assert metadata["far_target_effective"] == pytest.approx(0.5)
    assert metadata["far_target_adjusted"] is True
    assert metadata["far_resolution"] == pytest.approx(0.5)
    assert metadata["frr_target_requested"] == pytest.approx(0.5)
    assert metadata["frr_target_effective"] == pytest.approx(0.5)
    assert metadata["frr_target_adjusted"] is False
    assert metadata["frr_resolution"] == pytest.approx(0.5)
    assert metadata["t_low"] == result.t_low
    assert metadata["t_high"] == result.t_high
    assert metadata["far_at_t_high"] == pytest.approx(float(far[0]))
    assert metadata["frr_at_t_low"] == pytest.approx(float(frr[0]))
    assert metadata["dev_size"] == 4
    assert metadata["genuine_pairs"] == 2
    assert metadata["impostor_pairs"] == 2
    assert metadata["delta"] == pytest.approx(0.05)
    assert metadata["delta_provisional"] is True
    assert metadata["single_modality_bump"] == pytest.approx(0.1)
    assert metadata["provisional"] is False
    assert metadata["low_sample_size"] is True
    assert metadata["production_ready"] is False
    assert metadata["limitations"]


def test_calibration_selects_thresholds_with_effective_resolution_targets(
    tmp_path: Path,
) -> None:
    rows = _rows([0.1, 0.3, 0.9], [0.7, 0.5])
    scores_path = _write_scores(tmp_path / "scores_dev.csv", rows)
    thresholds_path = _write_initial_thresholds(tmp_path / "thresholds.json")
    metadata_path = tmp_path / "threshold_calibration.json"

    result = calibrate_thresholds(
        "dev",
        scores_path=scores_path,
        thresholds_path=thresholds_path,
        metadata_path=metadata_path,
        far_target=0.5,
        frr_target=0.01,
        seed=42,
    )

    expected_t_high = math.nextafter(_fused_diagonal(0.5), math.inf)
    expected_t_low = _fused_diagonal(0.3)

    assert result.far_target_effective == pytest.approx(0.5)
    assert result.frr_target_effective == pytest.approx(1.0 / 3.0)
    assert result.t_high == pytest.approx(expected_t_high)
    assert result.t_low == pytest.approx(expected_t_low)
    assert 0.0 <= result.t_low < result.t_high <= 1.0

    genuine = [_fused_diagonal(score) for score in [0.1, 0.3, 0.9]]
    impostor = [_fused_diagonal(score) for score in [0.7, 0.5]]
    far, _ = calibrator.far_frr(genuine, impostor, [result.t_high])
    _, frr = calibrator.far_frr(genuine, impostor, [result.t_low])
    assert float(far[0]) == pytest.approx(0.5)
    assert float(far[0]) <= result.far_target_effective
    assert float(frr[0]) == pytest.approx(1.0 / 3.0)
    assert float(frr[0]) <= result.frr_target_effective

    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    assert metadata["far_target_requested"] == pytest.approx(0.5)
    assert metadata["far_target_adjusted"] is False
    assert metadata["frr_target_requested"] == pytest.approx(0.01)
    assert metadata["frr_target_effective"] == pytest.approx(1.0 / 3.0)
    assert metadata["frr_target_adjusted"] is True


def test_calibration_raises_coarse_default_targets_to_empirical_resolution(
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
        far_target=0.01,
        frr_target=0.01,
        seed=42,
    )

    assert result.far_target_effective == pytest.approx(0.5)
    assert result.frr_target_effective == pytest.approx(0.5)
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    assert metadata["far_target_adjusted"] is True
    assert metadata["frr_target_adjusted"] is True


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
            [{"label": "genuine", "face_score": 0.8, "fp_score": 0.8}],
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
        (
            [
                {"label": "genuine", "face_score": -1.1, "fp_score": 0.8},
                {"label": "impostor", "face_score": 0.2, "fp_score": 0.2},
            ],
            "hors limites",
        ),
        (
            [
                {"label": "genuine", "face_score": 0.8, "fp_score": -0.1},
                {"label": "impostor", "face_score": 0.2, "fp_score": 0.2},
            ],
            "hors limites",
        ),
        (
            [
                {"label": "genuine", "face_score": 0.8, "fp_score": 1.1},
                {"label": "impostor", "face_score": 0.2, "fp_score": 0.2},
            ],
            "hors limites",
        ),
        (
            [
                {"label": "genuine", "face_score": "abc", "fp_score": 0.8},
                {"label": "impostor", "face_score": 0.2, "fp_score": 0.2},
            ],
            "non numérique",
        ),
        (
            [
                {"label": "inconnu", "face_score": 0.8, "fp_score": 0.8},
                {"label": "impostor", "face_score": 0.2, "fp_score": 0.2},
            ],
            "Label invalide",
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


def test_calibration_fails_when_frr_target_is_unattainable_below_t_high(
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
            frr_target=0.0,
        )

    assert not (tmp_path / "metadata.json").exists()


def test_calibration_is_reproducible(tmp_path: Path) -> None:
    scores_path = _write_scores(tmp_path / "scores_dev.csv", _separated_rows())
    runs = []
    for run_index in range(2):
        run_dir = tmp_path / f"run-{run_index}"
        thresholds_path = _write_initial_thresholds(run_dir / "thresholds.json")
        metadata_path = run_dir / "threshold_calibration.json"
        result = calibrate_thresholds(
            "dev",
            scores_path=scores_path,
            thresholds_path=thresholds_path,
            metadata_path=metadata_path,
            far_target=0.4,
            frr_target=0.5,
            seed=17,
        )
        runs.append(
            (
                result.t_low,
                result.t_high,
                result.thresholds_version,
                thresholds_path.read_bytes(),
                metadata_path.read_bytes(),
            )
        )

    assert runs[0] == runs[1]
    assert math.isfinite(runs[0][0])
    assert math.isfinite(runs[0][1])

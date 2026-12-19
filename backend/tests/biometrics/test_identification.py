"""Tests synthétiques des métriques d'identification 1:N."""

import csv
import importlib
import json
import sys
from itertools import combinations
from pathlib import Path

import pytest

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
if str(REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(REPOSITORY_ROOT))

fusion_package = importlib.import_module("backend.app.biometrics.fusion")
fusion_module = importlib.import_module("backend.app.biometrics.fusion.fuse")
fusion_normalize = importlib.import_module("backend.app.biometrics.fusion.normalize")
FusionConfig = fusion_package.FusionConfig
MinMaxNormalizer = fusion_normalize.MinMaxNormalizer

identification = importlib.import_module("eval.identification")
evaluate_identification = identification.evaluate_identification
thresholds_package = importlib.import_module("app.decision.thresholds")
Thresholds = thresholds_package.Thresholds


@pytest.fixture(autouse=True)
def _synthetic_fusion_config(monkeypatch):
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
    synthetic_thresholds = Thresholds.model_validate(
        {
            "t_low": 0.4,
            "t_high": 0.75,
            "delta": 0.05,
            "single_modality_bump": 0.1,
            "version": "test-thresholds-v1",
            "provisional": True,
        }
    )
    monkeypatch.setattr(
        identification,
        "load_thresholds",
        lambda path=None, **kwargs: synthetic_thresholds,
    )


def _score_rows(
    *,
    genuine_face: float = 0.9,
    genuine_fingerprint: float = 0.9,
    impostor_face: float = 0.1,
    impostor_fingerprint: float = 0.1,
) -> list[dict[str, object]]:
    samples = [
        (f"SUBJ_{subject_index:03d}", f"SAMPLE_{sample_index:04d}")
        for subject_index in range(1, 6)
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
                "face_score": genuine_face if genuine else impostor_face,
                "fp_score": (
                    genuine_fingerprint if genuine else impostor_fingerprint
                ),
            }
        )
    return rows


def _write_scores(
    path: Path,
    rows: list[dict[str, object]],
) -> Path:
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


def test_identification_returns_perfect_cmc_and_open_set_metrics(
    tmp_path: Path,
) -> None:
    scores_path = _write_scores(tmp_path / "scores_dev.csv", _score_rows())
    output_path = tmp_path / "identification.json"

    result = evaluate_identification(
        "dev",
        scores_path=scores_path,
        output_path=output_path,
    )

    assert result.cmc == {f"rank_{rank}": 1.0 for rank in range(1, 6)}
    assert result.fnir == 0.0
    assert result.fpir == 0.0
    assert result.gallery_subject_count == 4
    assert result.unknown_subject_count == 1
    assert result.known_probe_count == 4
    assert result.unknown_probe_count == 2
    assert result.thresholds_provisional is True

    saved = json.loads(output_path.read_text(encoding="utf-8"))
    assert saved["cmc"]["rank_1"] == 1.0
    assert saved["fnir"] == 0.0
    assert saved["fpir"] == 0.0
    assert "SUBJ_" not in output_path.read_text(encoding="utf-8")


def test_identification_counts_unknown_probes_accepted_at_t_high(
    tmp_path: Path,
) -> None:
    scores_path = _write_scores(
        tmp_path / "scores_dev.csv",
        _score_rows(impostor_face=0.8, impostor_fingerprint=0.8),
    )

    result = evaluate_identification(
        "dev",
        scores_path=scores_path,
        output_path=tmp_path / "identification.json",
    )

    assert result.cmc["rank_1"] == 1.0
    assert result.fpir == 1.0


def test_identification_rejects_non_dev_split(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="restricted to the dev split"):
        evaluate_identification(
            "test",
            scores_path=tmp_path / "scores_test.csv",
            output_path=tmp_path / "identification.json",
        )


def test_identification_accepts_test_only_in_frozen_mode(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    frozen_module = importlib.import_module("eval.freeze_guard")
    monkeypatch.setattr(
        frozen_module,
        "validate_frozen_configs",
        lambda **kwargs: (None, object()),
    )
    rows = _score_rows()
    scores_path = _write_scores(tmp_path / "scores_test.csv", rows)
    output_path = tmp_path / "identification_test.json"

    result = evaluate_identification(
        "test",
        scores_path=scores_path,
        output_path=output_path,
        frozen=True,
    )

    assert result.cmc["rank_1"] == 1.0
    assert result.fnir == 0.0
    assert result.available is True
    saved = json.loads(output_path.read_text(encoding="utf-8"))
    assert saved["split"] == "test"
    assert saved["available"] is True


def test_identification_test_frozen_records_unavailability_when_sample_too_small(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    frozen_module = importlib.import_module("eval.freeze_guard")
    monkeypatch.setattr(
        frozen_module,
        "validate_frozen_configs",
        lambda **kwargs: (None, object()),
    )
    rows = [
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
            "face_score": 0.1,
            "fp_score": 0.1,
        },
    ]
    scores_path = _write_scores(tmp_path / "scores_test.csv", rows)
    output_path = tmp_path / "identification_test.json"

    result = evaluate_identification(
        "test",
        scores_path=scores_path,
        output_path=output_path,
        frozen=True,
    )

    assert result.available is False
    assert result.cmc == {}
    assert result.fnir is None
    saved = json.loads(output_path.read_text(encoding="utf-8"))
    assert saved["available"] is False
    assert "Effectif insuffisant" in saved["reason"]
    assert saved["subject_count"] == 2
    assert saved["sample_count"] >= 2
    assert "SUBJ_" not in output_path.read_text(encoding="utf-8")


def test_identification_rejects_incomplete_pairwise_scores(
    tmp_path: Path,
) -> None:
    rows = [row for row in _score_rows() if row["label"] == "genuine"]
    scores_path = _write_scores(tmp_path / "scores_dev.csv", rows)

    with pytest.raises(ValueError, match="Couverture incomplète du CSV"):
        evaluate_identification(
            "dev",
            scores_path=scores_path,
            output_path=tmp_path / "identification.json",
        )

    assert not (tmp_path / "identification.json").exists()


def test_identification_rejects_invalid_scores(tmp_path: Path) -> None:
    rows = _score_rows()
    rows[0]["face_score"] = float("nan")
    scores_path = _write_scores(tmp_path / "scores_dev.csv", rows)

    with pytest.raises(ValueError, match="hors limites"):
        evaluate_identification(
            "dev",
            scores_path=scores_path,
            output_path=tmp_path / "identification.json",
        )

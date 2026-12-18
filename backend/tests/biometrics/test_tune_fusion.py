# backend/tests/biometrics/test_tune_fusion.py
"""Tests synthétiques du réglage dev-only des poids de fusion."""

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

tuning_module = importlib.import_module("eval.tune_fusion")
tune_fusion = tuning_module.tune_fusion

BASE_COLUMNS = ["label", "face_score", "fp_score"]
FULL_COLUMNS = [
    "subject_a",
    "sample_a",
    "subject_b",
    "sample_b",
    "label",
    "face_score",
    "fp_score",
]


def _write_rows(
    path: Path,
    rows: list[dict[str, object]],
    fieldnames: list[str] | None = None,
) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as scores_file:
        writer = csv.DictWriter(
            scores_file,
            fieldnames=fieldnames or BASE_COLUMNS,
        )
        writer.writeheader()
        writer.writerows(rows)
    return path


def _write_scores(path: Path) -> Path:
    genuine_face = [0.9, 0.8, 0.85, 0.95]
    impostor_face = [0.1, 0.2, 0.15, 0.25]
    genuine_fingerprint = [0.1, 0.2, 0.15, 0.25]
    impostor_fingerprint = [0.75, 0.8, 0.9, 0.85]

    rows = [
        {
            "label": label,
            "face_score": face_score,
            "fp_score": fingerprint_score,
        }
        for label, face_scores, fingerprint_scores in (
            ("genuine", genuine_face, genuine_fingerprint),
            ("impostor", impostor_face, impostor_fingerprint),
        )
        for face_score, fingerprint_score in zip(
            face_scores, fingerprint_scores, strict=True
        )
    ]
    return _write_rows(path, rows)


def _write_full_scores(path: Path) -> Path:
    rows = [
        {
            "subject_a": "S1",
            "sample_a": "s1",
            "subject_b": "S1",
            "sample_b": "s2",
            "label": "genuine",
            "face_score": 0.2,
            "fp_score": 0.9,
        },
        {
            "subject_a": "S1",
            "sample_a": "s2",
            "subject_b": "S1",
            "sample_b": "s3",
            "label": "genuine",
            "face_score": 0.1,
            "fp_score": 0.8,
        },
        {
            "subject_a": "S2",
            "sample_a": "s1",
            "subject_b": "S3",
            "sample_b": "s2",
            "label": "impostor",
            "face_score": 0.9,
            "fp_score": 0.2,
        },
        {
            "subject_a": "S2",
            "sample_a": "s2",
            "subject_b": "S3",
            "sample_b": "s3",
            "label": "impostor",
            "face_score": 0.8,
            "fp_score": 0.1,
        },
    ]
    return _write_rows(path, rows, FULL_COLUMNS)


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
    assert result.dev_samples == 8
    assert result.genuine_pairs == 4
    assert result.impostor_pairs == 4

    with sweep_path.open(encoding="utf-8", newline="") as sweep_file:
        reader = csv.DictReader(sweep_file)
        assert reader.fieldnames == [
            "w_face",
            "w_fingerprint",
            "eer",
            "genuine_pairs",
            "impostor_pairs",
            "total_pairs",
        ]
        sweep = list(reader)
    assert len(sweep) == 21
    assert [float(row["w_face"]) for row in sweep] == pytest.approx(
        [step / 20 for step in range(21)]
    )
    for row in sweep:
        assert float(row["w_face"]) + float(row["w_fingerprint"]) == pytest.approx(1.0)
        assert int(row["genuine_pairs"]) == 4
        assert int(row["impostor_pairs"]) == 4
        assert int(row["total_pairs"]) == 8
    assert result.eer == min(float(row["eer"]) for row in sweep)

    config = json.loads(config_path.read_text(encoding="utf-8"))
    assert config["provisional"] is False
    assert config["weights"]["face"] == pytest.approx(result.face_weight)
    assert config["weights"]["fingerprint"] == pytest.approx(result.fingerprint_weight)
    assert config["face_min"] == pytest.approx(0.1)
    assert config["face_max"] == pytest.approx(0.95)
    assert config["fp_min"] == pytest.approx(0.1)
    assert config["fp_max"] == pytest.approx(0.9)
    assert len(config["tuning"]["date"]) == 10
    assert config["tuning"]["seed"] == 42
    assert config["tuning"]["dev_size"] == 8
    assert config["tuning"]["dev_samples"] == 8
    assert config["tuning"]["genuine_pairs"] == 4
    assert config["tuning"]["impostor_pairs"] == 4
    assert config["tuning"]["total_pairs"] == 8
    assert config["tuning"]["split"] == "dev"
    assert config["tuning"]["dev_only"] is True
    assert config["tuning"]["low_sample_size"] is True
    assert config["tuning"]["production_ready"] is False
    assert "faible effectif" in config["tuning"]["limitations"]


def test_tuning_favors_better_fingerprint_modality_and_counts_samples(
    tmp_path: Path,
) -> None:
    scores_path = _write_full_scores(tmp_path / "scores_dev.csv")
    result = tune_fusion(
        "dev",
        scores_path=scores_path,
        sweep_path=tmp_path / "fusion_sweep.csv",
        config_path=tmp_path / "fusion.json",
    )

    assert result.face_weight < 0.5
    assert result.fingerprint_weight > 0.5
    assert result.dev_samples == 7
    config = json.loads((tmp_path / "fusion.json").read_text(encoding="utf-8"))
    assert config["tuning"]["dev_samples"] == 7
    assert config["weights"]["fingerprint"] == pytest.approx(result.fingerprint_weight)


@pytest.mark.parametrize("split", ["test", "DEV", "validation", ""])
def test_tuning_refuses_non_dev_split(tmp_path: Path, split: str) -> None:
    with pytest.raises(ValueError, match="restricted to the dev split"):
        tune_fusion(
            split,
            scores_path=tmp_path / "missing" / "scores_dev.csv",
            sweep_path=tmp_path / "sweep.csv",
            config_path=tmp_path / "fusion.json",
        )


def test_tuning_refuses_non_dev_split_with_optimized_python() -> None:
    script = (
        f"import sys; sys.path.insert(0, {str(REPOSITORY_ROOT)!r}); "
        "from eval.tune_fusion import tune_fusion; "
        "tune_fusion('test')"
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


def test_tuning_requires_canonical_dev_scores_filename(tmp_path: Path) -> None:
    scores_path = _write_scores(tmp_path / "scores_test.csv")

    with pytest.raises(ValueError, match="scores_dev.csv"):
        tune_fusion(
            "dev",
            scores_path=scores_path,
            sweep_path=tmp_path / "sweep.csv",
            config_path=tmp_path / "fusion.json",
        )


@pytest.mark.parametrize(
    ("rows", "error"),
    [
        ([], "Aucun score dev"),
        (
            [{"label": "impostor", "face_score": 0.1, "fp_score": 0.2}],
            "paires genuines et imposteurs",
        ),
        (
            [{"label": "genuine", "face_score": 0.1, "fp_score": 0.2}],
            "paires genuines et imposteurs",
        ),
        (
            [{"label": "inconnu", "face_score": 0.1, "fp_score": 0.2}],
            "Label invalide",
        ),
        (
            [
                {"label": "genuine", "face_score": "nan", "fp_score": 0.8},
                {"label": "impostor", "face_score": 0.1, "fp_score": 0.2},
            ],
            "hors limites",
        ),
        (
            [
                {"label": "genuine", "face_score": "abc", "fp_score": 0.8},
                {"label": "impostor", "face_score": 0.1, "fp_score": 0.2},
            ],
            "non numérique",
        ),
        (
            [
                {"label": "genuine", "face_score": 0.8, "fp_score": ""},
                {"label": "impostor", "face_score": 0.1, "fp_score": 0.2},
            ],
            "non numérique",
        ),
    ],
)
def test_tuning_rejects_insufficient_or_invalid_scores(
    tmp_path: Path,
    rows: list[dict[str, object]],
    error: str,
) -> None:
    scores_path = _write_rows(tmp_path / "scores_dev.csv", rows)

    with pytest.raises(ValueError, match=error):
        tune_fusion(
            "dev",
            scores_path=scores_path,
            sweep_path=tmp_path / "sweep.csv",
            config_path=tmp_path / "fusion.json",
        )


def test_tuning_rejects_missing_columns(tmp_path: Path) -> None:
    scores_path = _write_rows(
        tmp_path / "scores_dev.csv",
        [{"label": "genuine", "face_score": 0.9}],
        ["label", "face_score"],
    )

    with pytest.raises(ValueError, match="Colonnes manquantes"):
        tune_fusion(
            "dev",
            scores_path=scores_path,
            sweep_path=tmp_path / "sweep.csv",
            config_path=tmp_path / "fusion.json",
        )


def test_tuning_rejects_incomplete_or_empty_sample_identifiers(tmp_path: Path) -> None:
    incomplete = tmp_path / "incomplete" / "scores_dev.csv"
    _write_rows(
        incomplete,
        [{"subject_a": "S1", "label": "genuine", "face_score": 0.9, "fp_score": 0.9}],
        ["subject_a", "label", "face_score", "fp_score"],
    )
    with pytest.raises(ValueError, match="Colonnes d'identification incomplètes"):
        tune_fusion(
            "dev",
            scores_path=incomplete,
            sweep_path=tmp_path / "sweep.csv",
            config_path=tmp_path / "fusion.json",
        )

    empty_id = tmp_path / "empty_id" / "scores_dev.csv"
    row = {
        "subject_a": "S1",
        "sample_a": "",
        "subject_b": "S1",
        "sample_b": "s2",
        "label": "genuine",
        "face_score": 0.9,
        "fp_score": 0.9,
    }
    _write_rows(empty_id, [row], FULL_COLUMNS)
    with pytest.raises(ValueError, match="Identifiants d'échantillon manquants"):
        tune_fusion(
            "dev",
            scores_path=empty_id,
            sweep_path=tmp_path / "sweep.csv",
            config_path=tmp_path / "fusion.json",
        )


@pytest.mark.parametrize("constant_modality", ["face", "fingerprint"])
def test_tuning_rejects_constant_modality(
    tmp_path: Path,
    constant_modality: str,
) -> None:
    face_scores = (
        [0.1, 0.1, 0.1, 0.1]
        if constant_modality == "face"
        else [0.9, 0.8, 0.2, 0.1]
    )
    fingerprint_scores = (
        [0.2, 0.2, 0.2, 0.2]
        if constant_modality == "fingerprint"
        else [0.9, 0.8, 0.2, 0.1]
    )
    rows = [
        {
            "label": label,
            "face_score": face_score,
            "fp_score": fingerprint_score,
        }
        for label, face_score, fingerprint_score in zip(
            ["genuine", "genuine", "impostor", "impostor"],
            face_scores,
            fingerprint_scores,
            strict=True,
        )
    ]
    scores_path = _write_rows(tmp_path / "scores_dev.csv", rows)

    with pytest.raises(ValueError, match="all scores are identical"):
        tune_fusion(
            "dev",
            scores_path=scores_path,
            sweep_path=tmp_path / "sweep.csv",
            config_path=tmp_path / "fusion.json",
        )


def test_equal_eer_prefers_balanced_weights(tmp_path: Path) -> None:
    rows = [
        {"label": "genuine", "face_score": 0.9, "fp_score": 0.9},
        {"label": "genuine", "face_score": 0.8, "fp_score": 0.8},
        {"label": "impostor", "face_score": 0.2, "fp_score": 0.2},
        {"label": "impostor", "face_score": 0.1, "fp_score": 0.1},
    ]
    scores_path = _write_rows(tmp_path / "scores_dev.csv", rows)

    result = tune_fusion(
        "dev",
        scores_path=scores_path,
        sweep_path=tmp_path / "sweep.csv",
        config_path=tmp_path / "fusion.json",
    )

    assert result.face_weight == pytest.approx(0.5)
    assert result.fingerprint_weight == pytest.approx(0.5)
    with (tmp_path / "sweep.csv").open(encoding="utf-8", newline="") as sweep_file:
        sweep = list(csv.DictReader(sweep_file))
    assert {float(row["eer"]) for row in sweep} == {0.0}


def test_tuning_sweep_and_selection_are_reproducible(tmp_path: Path) -> None:
    scores_path = _write_scores(tmp_path / "scores_dev.csv")
    first = tune_fusion(
        "dev",
        scores_path=scores_path,
        sweep_path=tmp_path / "first_sweep.csv",
        config_path=tmp_path / "first_fusion.json",
        seed=17,
    )
    second = tune_fusion(
        "dev",
        scores_path=scores_path,
        sweep_path=tmp_path / "second_sweep.csv",
        config_path=tmp_path / "second_fusion.json",
        seed=17,
    )

    assert (tmp_path / "first_sweep.csv").read_bytes() == (
        tmp_path / "second_sweep.csv"
    ).read_bytes()
    assert first.face_weight == second.face_weight
    assert first.fingerprint_weight == second.fingerprint_weight
    assert first.eer == second.eer
    assert first.genuine_pairs == second.genuine_pairs
    assert first.impostor_pairs == second.impostor_pairs


def test_failed_write_restores_existing_outputs(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    scores_path = _write_scores(tmp_path / "scores_dev.csv")
    sweep_path = tmp_path / "fusion_sweep.csv"
    config_path = tmp_path / "fusion.json"
    sweep_path.write_bytes(b"ancien balayage\n")
    config_path.write_bytes(b"ancienne configuration\n")
    original_write = tuning_module._atomic_write_bytes
    failures = {"remaining": 1}

    def flaky_write(path: Path, payload: bytes) -> None:
        if path == config_path and failures["remaining"]:
            failures["remaining"] -= 1
            raise OSError("échec simulé")
        original_write(path, payload)

    monkeypatch.setattr(tuning_module, "_atomic_write_bytes", flaky_write)

    with pytest.raises(OSError, match="échec simulé"):
        tune_fusion(
            "dev",
            scores_path=scores_path,
            sweep_path=sweep_path,
            config_path=config_path,
        )

    assert sweep_path.read_bytes() == b"ancien balayage\n"
    assert config_path.read_bytes() == b"ancienne configuration\n"

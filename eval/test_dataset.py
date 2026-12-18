# eval/test_dataset.py
"""Tests du chargement et des contrôles du manifeste d'évaluation."""

from __future__ import annotations

import csv
from pathlib import Path, PurePosixPath

import pytest

from eval.dataset import load_dataset

CSV_COLUMNS = ["subject_id", "split", "face_paths", "finger_paths"]
EXAMPLE_MANIFEST = Path(__file__).resolve().parent / "subjects.example.csv"


def _example_rows() -> tuple[list[str], list[dict[str, str]]]:
    with EXAMPLE_MANIFEST.open(encoding="utf-8", newline="") as csv_file:
        reader = csv.DictReader(csv_file)
        assert reader.fieldnames is not None
        return list(reader.fieldnames), list(reader)


def _write_manifest(path: Path, rows: list[dict[str, str]]) -> Path:
    with path.open("w", encoding="utf-8", newline="") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    return path


def _subject(subject_id: str, split: str, face_count: int = 2) -> dict[str, str]:
    return {
        "subject_id": subject_id,
        "split": split,
        "face_paths": ";".join(f"faces/{subject_id}_{i}.jpg" for i in range(face_count)),
        "finger_paths": ";".join(f"fingers/{subject_id}_{i}.tif" for i in range(2)),
    }


def test_loads_subjects_by_split_and_resolves_paths(tmp_path: Path) -> None:
    manifest = _write_manifest(
        tmp_path / "subjects.csv",
        [_subject("SUBJ_001", "dev"), _subject("SUBJ_002", "test")],
    )
    data_dir = tmp_path / "dataset"

    dataset = load_dataset(manifest, data_dir)

    assert [item.subject_id for item in dataset["dev"]] == ["SUBJ_001"]
    assert [item.subject_id for item in dataset["test"]] == ["SUBJ_002"]
    assert dataset["dev"][0].face_paths[0] == data_dir.resolve() / "faces/SUBJ_001_0.jpg"
    assert len(dataset["dev"][0].finger_paths) == 2


def test_rejects_subject_overlap_between_splits(tmp_path: Path) -> None:
    manifest = _write_manifest(
        tmp_path / "subjects.csv",
        [_subject("SUBJ_001", "dev"), _subject("SUBJ_001", "test")],
    )

    with pytest.raises(AssertionError, match="Fuite entre les splits"):
        load_dataset(manifest, data_dir=None)


def test_rejects_subject_with_only_one_sample_per_modality(tmp_path: Path) -> None:
    manifest = _write_manifest(
        tmp_path / "subjects.csv",
        [_subject("SUBJ_001", "dev", face_count=1)],
    )

    with pytest.raises(ValueError, match="au moins 2 requis pour former des paires genuines"):
        load_dataset(manifest, data_dir=None)


def test_example_manifest_has_exact_columns_and_valid_splits() -> None:
    fieldnames, rows = _example_rows()

    assert fieldnames == CSV_COLUMNS
    assert rows
    assert all(row["split"] in {"dev", "test"} for row in rows)


def test_example_manifest_paths_are_relative_with_four_samples_per_modality() -> None:
    _, rows = _example_rows()

    for row in rows:
        for column in ("face_paths", "finger_paths"):
            raw_paths = row[column].split(";")
            assert len(raw_paths) == 4
            for raw_path in raw_paths:
                assert raw_path
                path = PurePosixPath(raw_path)
                assert not path.is_absolute()
                assert path.parts
                assert ".." not in path.parts
                assert ":" not in raw_path


def test_example_manifest_contains_only_fictitious_identifiers() -> None:
    _, rows = _example_rows()

    for row in rows:
        assert row["subject_id"].startswith("SUBJ_EXAMPLE_")
        for raw_path in row["face_paths"].split(";"):
            parts = PurePosixPath(raw_path).parts
            assert parts[:2] == ("lfw", "lfw_funneled")
            assert parts[2].startswith("EXAMPLE_SUBJECT_")
            assert parts[3].startswith(f"{parts[2]}_")
        for raw_path in row["finger_paths"].split(";"):
            parts = PurePosixPath(raw_path).parts
            assert parts[:2] == ("fvc", "FVC_EXAMPLE_DB")
            assert parts[2].startswith("EXAMPLE_FINGER_")

# eval/test_compute_scores.py
"""Tests de calcul des paires biométriques avec services d'extraction factices."""

from __future__ import annotations

import csv
from pathlib import Path

import pytest

from eval.compute_scores import CSV_COLUMNS, compute_scores
from eval.dataset import EvaluationSubject


class _FakeService:
    def __init__(self) -> None:
        self.extraction_count = 0

    def extract_template(self, image: bytes) -> bytes:
        self.extraction_count += 1
        return image

    def serialize_template(self, template: object) -> bytes:
        assert isinstance(template, bytes)
        return template

    def deserialize_template(self, data: bytes) -> bytes:
        return data

    def compare(self, a: object, b: object) -> float:
        assert isinstance(a, bytes)
        assert isinstance(b, bytes)
        return (a[0] + b[0]) / 510


def _create_dataset(root: Path, sample_counts: list[int]) -> dict[str, list[EvaluationSubject]]:
    subjects: list[EvaluationSubject] = []
    for subject_number, sample_count in enumerate(sample_counts, start=1):
        subject_id = f"SUBJ_{subject_number:03d}"
        faces: list[Path] = []
        fingers: list[Path] = []
        for sample_index in range(sample_count):
            face_path = root / "faces" / f"{subject_id}_{sample_index}.jpg"
            finger_path = root / "fingers" / f"{subject_id}_{sample_index}.tif"
            face_path.parent.mkdir(parents=True, exist_ok=True)
            finger_path.parent.mkdir(parents=True, exist_ok=True)
            face_path.write_bytes(bytes([subject_number * 10 + sample_index]))
            finger_path.write_bytes(bytes([subject_number * 20 + sample_index]))
            faces.append(face_path)
            fingers.append(finger_path)
        subjects.append(
            EvaluationSubject(
                subject_id=subject_id,
                face_paths=tuple(faces),
                finger_paths=tuple(fingers),
            )
        )
    return {"dev": subjects, "test": []}


def _read_rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as csv_file:
        reader = csv.DictReader(csv_file)
        assert reader.fieldnames == list(CSV_COLUMNS)
        return list(reader)


def test_computes_expected_genuine_and_impostor_pair_counts(tmp_path: Path) -> None:
    dataset = _create_dataset(tmp_path / "data", [2, 2, 2])
    face_service = _FakeService()
    fingerprint_service = _FakeService()

    output_path = compute_scores(
        "dev",
        dataset=dataset,
        cache_dir=tmp_path / "cache",
        results_dir=tmp_path / "results",
        face_service=face_service,
        fingerprint_service=fingerprint_service,
    )

    rows = _read_rows(output_path)
    assert sum(row["label"] == "genuine" for row in rows) == 3
    assert sum(row["label"] == "impostor" for row in rows) == 12
    assert len(rows) == 15
    assert all(-1.0 <= float(row["face_score"]) <= 1.0 for row in rows)
    assert all(0.0 <= float(row["fp_score"]) <= 1.0 for row in rows)
    assert all(row["sample_a"].startswith("SAMPLE_") for row in rows)
    assert all("faces" not in str(row) and "fingers" not in str(row) for row in rows)
    assert face_service.extraction_count == 6
    assert fingerprint_service.extraction_count == 6


def test_impostor_sampling_is_seeded_and_capped_and_cache_is_reused(
    tmp_path: Path,
) -> None:
    dataset = _create_dataset(tmp_path / "data", [3, 3, 3])
    face_service = _FakeService()
    fingerprint_service = _FakeService()
    options = {
        "dataset": dataset,
        "cache_dir": tmp_path / "cache",
        "max_impostor_pairs": 4,
        "seed": 42,
        "face_service": face_service,
        "fingerprint_service": fingerprint_service,
    }

    first = compute_scores("dev", results_dir=tmp_path / "run1", **options)
    second = compute_scores("dev", results_dir=tmp_path / "run2", **options)

    assert first.read_bytes() == second.read_bytes()
    rows = _read_rows(first)
    assert sum(row["label"] == "genuine" for row in rows) == 9
    assert sum(row["label"] == "impostor" for row in rows) == 4
    assert face_service.extraction_count == 9
    assert fingerprint_service.extraction_count == 9


def test_rejects_misaligned_modality_sample_counts(tmp_path: Path) -> None:
    dataset = _create_dataset(tmp_path / "data", [2])
    subject = dataset["dev"][0]
    dataset["dev"][0] = EvaluationSubject(
        subject_id=subject.subject_id,
        face_paths=subject.face_paths,
        finger_paths=subject.finger_paths[:1],
    )

    with pytest.raises(ValueError, match="doivent être appariés par index"):
        compute_scores(
            "dev",
            dataset=dataset,
            cache_dir=tmp_path / "cache",
            results_dir=tmp_path / "results",
            face_service=_FakeService(),
            fingerprint_service=_FakeService(),
        )

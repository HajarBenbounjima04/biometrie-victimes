# eval/test_compute_scores.py
"""Tests de calcul des paires biométriques avec services d'extraction factices."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest

from backend.app.biometrics.errors import AcquisitionError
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


class _SelectiveFailureService(_FakeService):
    def __init__(self, failures: dict[bytes, Exception]) -> None:
        super().__init__()
        self.failures = failures
        self.compared: list[tuple[bytes, bytes]] = []

    def extract_template(self, image: bytes) -> bytes:
        self.extraction_count += 1
        failure = self.failures.get(image)
        if failure is not None:
            raise failure
        return image

    def compare(self, a: object, b: object) -> float:
        assert isinstance(a, bytes)
        assert isinstance(b, bytes)
        score = super().compare(a, b)
        self.compared.append((a, b))
        return score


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


def _read_json(path: Path) -> dict[str, object]:
    return json.loads(path.read_text(encoding="utf-8"))


def _assert_excluded_sample_is_absent(
    rows: list[dict[str, str]],
    subject_id: str,
    sample_id: str,
) -> None:
    excluded = (subject_id, sample_id)
    assert all(
        (row["subject_a"], row["sample_a"]) != excluded
        and (row["subject_b"], row["sample_b"]) != excluded
        for row in rows
    )


def _assert_report_has_no_identity_or_path(
    report_text: str,
    tmp_path: Path,
) -> None:
    forbidden = (
        str(tmp_path),
        "SUBJ_",
        "SAMPLE_",
        "faces",
        "fingers",
        ".jpg",
        ".tif",
    )
    assert all(item not in report_text for item in forbidden)


def test_face_acquisition_error_excludes_sample_from_both_modalities(
    tmp_path: Path,
) -> None:
    dataset = _create_dataset(tmp_path / "data", [2, 1])
    excluded_subject = dataset["dev"][0]
    excluded_face = excluded_subject.face_paths[0].read_bytes()
    excluded_fingerprint = excluded_subject.finger_paths[0].read_bytes()
    face_service = _SelectiveFailureService(
        {excluded_face: AcquisitionError("FACE_MULTIPLE", "multiple faces detected")}
    )
    fingerprint_service = _SelectiveFailureService({})
    results_dir = tmp_path / "results"

    output_path = compute_scores(
        "dev",
        dataset=dataset,
        cache_dir=tmp_path / "cache",
        results_dir=results_dir,
        max_impostor_pairs=100,
        seed=7,
        face_service=face_service,
        fingerprint_service=fingerprint_service,
    )

    rows = _read_rows(output_path)
    assert len(rows) == 1
    assert rows[0]["label"] == "impostor"
    _assert_excluded_sample_is_absent(rows, "SUBJ_001", "SAMPLE_0001")
    assert face_service.extraction_count == 3
    assert fingerprint_service.extraction_count == 3
    assert all(excluded_face not in pair for pair in face_service.compared)
    assert all(excluded_fingerprint not in pair for pair in fingerprint_service.compared)

    report_text = (results_dir / "exclusions_dev.json").read_text(encoding="utf-8")
    assert json.loads(report_text) == {
        "split": "dev",
        "eligible_samples": 2,
        "excluded_samples": 1,
        "errors_by_modality": {
            "face": {"FACE_MULTIPLE": 1},
            "fingerprint": {},
        },
    }
    _assert_report_has_no_identity_or_path(report_text, tmp_path)


def test_fingerprint_acquisition_error_excludes_sample_from_both_modalities(
    tmp_path: Path,
) -> None:
    dataset = _create_dataset(tmp_path / "data", [2, 1])
    excluded_subject = dataset["dev"][0]
    excluded_face = excluded_subject.face_paths[0].read_bytes()
    excluded_fingerprint = excluded_subject.finger_paths[0].read_bytes()
    face_service = _SelectiveFailureService({})
    fingerprint_service = _SelectiveFailureService(
        {excluded_fingerprint: AcquisitionError("FP_LOW_CONTRAST", "low contrast")}
    )
    results_dir = tmp_path / "results"

    output_path = compute_scores(
        "dev",
        dataset=dataset,
        cache_dir=tmp_path / "cache",
        results_dir=results_dir,
        max_impostor_pairs=100,
        seed=7,
        face_service=face_service,
        fingerprint_service=fingerprint_service,
    )

    rows = _read_rows(output_path)
    assert len(rows) == 1
    assert rows[0]["label"] == "impostor"
    _assert_excluded_sample_is_absent(rows, "SUBJ_001", "SAMPLE_0001")
    assert face_service.extraction_count == 3
    assert fingerprint_service.extraction_count == 3
    assert all(excluded_face not in pair for pair in face_service.compared)
    assert all(excluded_fingerprint not in pair for pair in fingerprint_service.compared)

    report_text = (results_dir / "exclusions_dev.json").read_text(encoding="utf-8")
    assert json.loads(report_text) == {
        "split": "dev",
        "eligible_samples": 2,
        "excluded_samples": 1,
        "errors_by_modality": {
            "face": {},
            "fingerprint": {"FP_LOW_CONTRAST": 1},
        },
    }
    _assert_report_has_no_identity_or_path(report_text, tmp_path)


def test_two_acquisition_errors_on_same_sample_are_both_counted(
    tmp_path: Path,
) -> None:
    dataset = _create_dataset(tmp_path / "data", [2, 1])
    excluded_subject = dataset["dev"][0]
    excluded_face = excluded_subject.face_paths[0].read_bytes()
    excluded_fingerprint = excluded_subject.finger_paths[0].read_bytes()
    face_service = _SelectiveFailureService(
        {excluded_face: AcquisitionError("FACE_MULTIPLE", "multiple faces detected")}
    )
    fingerprint_service = _SelectiveFailureService(
        {
            excluded_fingerprint: AcquisitionError(
                "FP_TOO_FEW_MINUTIAE", "not enough minutiae"
            )
        }
    )
    results_dir = tmp_path / "results"

    output_path = compute_scores(
        "dev",
        dataset=dataset,
        cache_dir=tmp_path / "cache",
        results_dir=results_dir,
        max_impostor_pairs=100,
        seed=7,
        face_service=face_service,
        fingerprint_service=fingerprint_service,
    )

    rows = _read_rows(output_path)
    assert len(rows) == 1
    _assert_excluded_sample_is_absent(rows, "SUBJ_001", "SAMPLE_0001")
    assert face_service.extraction_count == 3
    assert fingerprint_service.extraction_count == 3
    assert all(excluded_face not in pair for pair in face_service.compared)
    assert all(excluded_fingerprint not in pair for pair in fingerprint_service.compared)

    report_text = (results_dir / "exclusions_dev.json").read_text(encoding="utf-8")
    assert json.loads(report_text) == {
        "split": "dev",
        "eligible_samples": 2,
        "excluded_samples": 1,
        "errors_by_modality": {
            "face": {"FACE_MULTIPLE": 1},
            "fingerprint": {"FP_TOO_FEW_MINUTIAE": 1},
        },
    }
    _assert_report_has_no_identity_or_path(report_text, tmp_path)


@pytest.mark.parametrize("failing_modality", ["face", "fingerprint"])
def test_unexpected_technical_error_is_not_swallowed(
    tmp_path: Path,
    failing_modality: str,
) -> None:
    dataset = _create_dataset(tmp_path / "data", [1])
    subject = dataset["dev"][0]
    face_paths = subject.face_paths if failing_modality == "face" else ()
    finger_paths = subject.finger_paths if failing_modality == "fingerprint" else ()
    failure = RuntimeError("technical failure")
    face_failures = {
        path.read_bytes(): failure for path in face_paths
    }
    finger_failures = {
        path.read_bytes(): failure for path in finger_paths
    }
    results_dir = tmp_path / "results"

    with pytest.raises(RuntimeError, match="technical failure"):
        compute_scores(
            "dev",
            dataset=dataset,
            cache_dir=tmp_path / "cache",
            results_dir=results_dir,
            face_service=_SelectiveFailureService(face_failures),
            fingerprint_service=_SelectiveFailureService(finger_failures),
        )

    assert not (results_dir / "exclusions_dev.json").exists()
    assert not (results_dir / "scores_dev.csv").exists()


def test_no_valid_sample_fails_cleanly_and_reports_exclusions(
    tmp_path: Path,
) -> None:
    dataset = _create_dataset(tmp_path / "data", [1, 1])
    face_failures = {
        path.read_bytes(): AcquisitionError("FACE_NONE", "no face detected")
        for subject in dataset["dev"]
        for path in subject.face_paths
    }
    finger_failures = {
        path.read_bytes(): AcquisitionError("FP_DECODE_ERROR", "decode failed")
        for subject in dataset["dev"]
        for path in subject.finger_paths
    }
    face_service = _SelectiveFailureService(face_failures)
    fingerprint_service = _SelectiveFailureService(finger_failures)
    results_dir = tmp_path / "results"

    with pytest.raises(ValueError, match="Aucun échantillon valide dans le split 'dev'"):
        compute_scores(
            "dev",
            dataset=dataset,
            cache_dir=tmp_path / "cache",
            results_dir=results_dir,
            face_service=face_service,
            fingerprint_service=fingerprint_service,
        )

    assert not (results_dir / "scores_dev.csv").exists()
    assert face_service.extraction_count == 2
    assert fingerprint_service.extraction_count == 2
    assert face_service.compared == []
    assert fingerprint_service.compared == []
    report_text = (results_dir / "exclusions_dev.json").read_text(encoding="utf-8")
    assert json.loads(report_text) == {
        "split": "dev",
        "eligible_samples": 0,
        "excluded_samples": 2,
        "errors_by_modality": {
            "face": {"FACE_NONE": 2},
            "fingerprint": {"FP_DECODE_ERROR": 2},
        },
    }
    _assert_report_has_no_identity_or_path(report_text, tmp_path)


def test_exclusions_and_scores_are_reproducible_with_cache(
    tmp_path: Path,
) -> None:
    dataset = _create_dataset(tmp_path / "data", [2, 2])
    excluded_face = dataset["dev"][0].face_paths[0].read_bytes()
    face_service = _SelectiveFailureService(
        {excluded_face: AcquisitionError("FACE_MULTIPLE", "multiple faces detected")}
    )
    fingerprint_service = _SelectiveFailureService({})
    cache_dir = tmp_path / "cache"
    options = {
        "dataset": dataset,
        "cache_dir": cache_dir,
        "max_impostor_pairs": 50,
        "seed": 123,
        "face_service": face_service,
        "fingerprint_service": fingerprint_service,
    }

    first = compute_scores("dev", results_dir=tmp_path / "run1", **options)
    second = compute_scores("dev", results_dir=tmp_path / "run2", **options)

    assert first.read_bytes() == second.read_bytes()
    first_report = (tmp_path / "run1" / "exclusions_dev.json").read_bytes()
    second_report = (tmp_path / "run2" / "exclusions_dev.json").read_bytes()
    assert first_report == second_report
    assert _read_json(tmp_path / "run1" / "exclusions_dev.json") == {
        "split": "dev",
        "eligible_samples": 3,
        "excluded_samples": 1,
        "errors_by_modality": {
            "face": {"FACE_MULTIPLE": 1},
            "fingerprint": {},
        },
    }
    rows = _read_rows(first)
    _assert_excluded_sample_is_absent(rows, "SUBJ_001", "SAMPLE_0001")
    assert sum(row["label"] == "genuine" for row in rows) == 1
    assert sum(row["label"] == "impostor" for row in rows) == 2
    assert face_service.extraction_count == 5
    assert fingerprint_service.extraction_count == 4

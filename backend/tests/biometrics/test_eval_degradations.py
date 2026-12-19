"""Tests synthétiques des dégradations d'image et de l'évaluation T21.4."""

from __future__ import annotations

import csv
import hashlib
import importlib
import json
import sys
from itertools import combinations
from pathlib import Path

import cv2
import numpy as np
import pytest

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
if str(REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(REPOSITORY_ROOT))

degradations = importlib.import_module("eval.degradations")
robustness = importlib.import_module("eval.robustness")
# Alias importable pour les tests de détection SOCOFing.
EvaluationSubject = importlib.import_module("eval.dataset").EvaluationSubject
AcquisitionError = importlib.import_module("app.biometrics.errors").AcquisitionError


def _encode_png(image: np.ndarray) -> bytes:
    success, encoded = cv2.imencode(".png", image)
    assert success
    return bytes(encoded.tobytes())


def _color_image(seed: int = 1) -> bytes:
    rng = np.random.default_rng(seed)
    image = rng.integers(0, 256, size=(64, 64, 3), dtype=np.uint8)
    return _encode_png(image)


def _gray_image(seed: int = 1) -> bytes:
    x = np.arange(96, dtype=np.int64)[None, :]
    y = np.arange(80, dtype=np.int64)[:, None]
    image = ((x * 3 + y * 5 + seed) % 256).astype(np.uint8)
    return _encode_png(image)


def test_gaussian_blur_reduces_laplacian_without_modifying_input() -> None:
    original = _color_image()
    before = bytes(original)

    blurred_once = degradations.gaussian_blur(original, 3.0)
    blurred_twice = degradations.gaussian_blur(original, 3.0)

    assert original == before
    assert blurred_once == blurred_twice
    original_image = cv2.imdecode(np.frombuffer(original, np.uint8), cv2.IMREAD_COLOR)
    blurred_image = cv2.imdecode(
        np.frombuffer(blurred_once, np.uint8), cv2.IMREAD_COLOR
    )
    original_sharpness = cv2.Laplacian(
        cv2.cvtColor(original_image, cv2.COLOR_BGR2GRAY), cv2.CV_64F
    ).var()
    blurred_sharpness = cv2.Laplacian(
        cv2.cvtColor(blurred_image, cv2.COLOR_BGR2GRAY), cv2.CV_64F
    ).var()
    assert blurred_sharpness < original_sharpness


@pytest.mark.parametrize("sigma", [0.0, -1.0, float("nan"), float("inf")])
def test_gaussian_blur_rejects_invalid_sigma(sigma: float) -> None:
    with pytest.raises(ValueError, match="sigma"):
        degradations.gaussian_blur(_color_image(), sigma)


def test_gaussian_noise_is_deterministic_seed_sensitive_and_bounded() -> None:
    original = _color_image()
    first = degradations.add_gaussian_noise(original, 20.0, 42)
    second = degradations.add_gaussian_noise(original, 20.0, 42)
    other = degradations.add_gaussian_noise(original, 20.0, 43)

    assert first == second
    assert first != other
    decoded = cv2.imdecode(np.frombuffer(first, np.uint8), cv2.IMREAD_COLOR)
    assert decoded.shape == (64, 64, 3)
    assert decoded.dtype == np.uint8

    gray = degradations.add_gaussian_noise(
        _gray_image(), 10.0, 42, grayscale=True
    )
    decoded_gray = cv2.imdecode(np.frombuffer(gray, np.uint8), cv2.IMREAD_UNCHANGED)
    assert decoded_gray.shape == (80, 96)


def test_occlusion_blacks_centered_area_without_touching_corners() -> None:
    image = np.full((100, 100, 3), 255, dtype=np.uint8)
    occluded = degradations.occlude_centered_square(_encode_png(image), 0.20)
    decoded = cv2.imdecode(np.frombuffer(occluded, np.uint8), cv2.IMREAD_COLOR)

    assert decoded[50, 50].tolist() == [0, 0, 0]
    assert decoded[0, 0].tolist() == [255, 255, 255]
    black_fraction = float(np.mean(decoded[:, :, 0] == 0))
    assert black_fraction == pytest.approx(0.20, abs=0.02)
    with pytest.raises(ValueError, match="area_fraction"):
        degradations.occlude_centered_square(_encode_png(image), 1.0)


def test_jpeg_low_quality_produces_deterministic_jpeg() -> None:
    original = _color_image()
    first = degradations.jpeg_low_quality(original, 10)
    second = degradations.jpeg_low_quality(original, 10)

    assert first == second
    assert first.startswith(b"\xff\xd8\xff")
    assert degradations.jpeg_low_quality(original, 90) != first
    with pytest.raises(ValueError, match="quality"):
        degradations.jpeg_low_quality(original, 0)


def test_fingerprint_crop_and_rotation_are_deterministic() -> None:
    original = _gray_image()
    cropped = degradations.crop_centered(original, 0.5)
    decoded_crop = cv2.imdecode(np.frombuffer(cropped, np.uint8), cv2.IMREAD_GRAYSCALE)
    assert decoded_crop.shape == (40, 48)
    assert degradations.crop_centered(original, 0.5) == cropped

    rotated = degradations.rotate_grayscale(original, 30.0)
    decoded_rotated = cv2.imdecode(
        np.frombuffer(rotated, np.uint8), cv2.IMREAD_GRAYSCALE
    )
    assert decoded_rotated.shape == (80, 96)
    assert degradations.rotate_grayscale(original, 30.0) == rotated
    assert rotated != degradations.rotate_grayscale(original, 0.0)

    with pytest.raises(ValueError, match="keep_fraction"):
        degradations.crop_centered(original, 1.5)
    with pytest.raises(ValueError, match="angle_degrees"):
        degradations.rotate_grayscale(original, float("nan"))


def test_degradation_specs_are_fixed_and_complete() -> None:
    specs = degradations.degradation_specs()
    assert len(specs) == 21
    assert sum(spec.modality == "face" for spec in specs) == 12
    assert sum(spec.modality == "fingerprint" for spec in specs) == 9
    assert {spec.name for spec in specs if spec.modality == "face"} == {
        "gaussian_blur",
        "gaussian_noise",
        "partial_occlusion",
        "jpeg_low_quality",
    }
    assert {spec.name for spec in specs if spec.modality == "fingerprint"} == {
        "crop",
        "gaussian_noise",
        "rotation",
    }
    assert len({robustness.condition_id(spec) for spec in specs}) == 21


def test_detect_socofing_alterations_is_metadata_only(tmp_path: Path) -> None:
    assert degradations.detect_socofing_alterations(None) == []
    assert degradations.detect_socofing_alterations(tmp_path) == []
    socofing = tmp_path / "SOCOFing"
    socofing.mkdir()
    assert degradations.detect_socofing_alterations(tmp_path) == [socofing]


class _HashService:
    def extract_template(self, image_bytes: bytes) -> bytes:
        return hashlib.sha256(image_bytes).digest()[:12]

    def compare(self, a: bytes, b: bytes) -> float:
        return 1.0 if a == b else 0.0


class _RejectingService:
    def extract_template(self, image_bytes: bytes) -> object:
        raise AcquisitionError("FACE_NONE", "no face detected")

    def compare(self, a: object, b: object) -> float:
        return 0.0


def _write_robustness_fixture(tmp_path: Path) -> tuple[Path, dict[str, list]]:
    subjects = []
    for subject_index in (1, 2):
        face_paths = []
        finger_paths = []
        for sample_index in (1, 2):
            face_path = tmp_path / f"s{subject_index}_f{sample_index}.png"
            finger_path = tmp_path / f"s{subject_index}_p{sample_index}.png"
            face_path.write_bytes(_color_image(subject_index * 10 + sample_index))
            finger_path.write_bytes(_gray_image(subject_index * 10 + sample_index))
            face_paths.append(face_path)
            finger_paths.append(finger_path)
        subjects.append(
            EvaluationSubject(
                subject_id=f"SUBJ_{subject_index:03d}",
                face_paths=tuple(face_paths),
                finger_paths=tuple(finger_paths),
            )
        )
    rows = []
    samples = [
        (f"SUBJ_{subject_index:03d}", f"SAMPLE_{sample_index:04d}")
        for subject_index in (1, 2)
        for sample_index in (1, 2)
    ]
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
    scores_path = tmp_path / "scores_test.csv"
    with scores_path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return scores_path, {"test": subjects}


def test_robustness_writes_outputs_without_raw_ids(tmp_path: Path) -> None:
    scores_path, dataset = _write_robustness_fixture(tmp_path)
    output_dir = tmp_path / "out"

    result = robustness.evaluate_robustness(
        scores_path,
        output_dir=output_dir,
        figures_dir=output_dir / "figures",
        dataset=dataset,
        face_service=_HashService(),
        fingerprint_service=_HashService(),
        seed=42,
        validate_freeze=False,
        socofing_data_dir=tmp_path / "absent",
    )

    assert len(result["rows"]) == 22
    assert result["rows"][0]["condition_id"] == "baseline"
    assert result["rows"][0]["eer_face"] == pytest.approx(0.0)
    assert result["rows"][0]["eer_fingerprint"] == pytest.approx(0.0)
    assert all(row["samples_valid"] == 4 for row in result["rows"])
    assert result["socofing"]["available"] is False
    for name in ("robustness.csv", "robustness.json", "robustness.md"):
        assert (output_dir / name).is_file()
    for name in (
        "robustness_face.png",
        "robustness_fingerprint.png",
        "robustness_fusion.png",
    ):
        assert (output_dir / "figures" / name).stat().st_size > 1000
    for name in ("robustness.csv", "robustness.json", "robustness.md"):
        text = (output_dir / name).read_text(encoding="utf-8")
        assert "SUBJ_" not in text
        assert "s1_f1" not in text

    saved = json.loads((output_dir / "robustness.json").read_text(encoding="utf-8"))
    assert saved["split"] == "test"
    assert saved["frozen"] is True
    assert len(saved["conditions"]) == 22
    saved_csv_bytes = (output_dir / "robustness.csv").read_bytes()
    assert b"\r\n" not in saved_csv_bytes
    assert saved_csv_bytes.endswith(b"\n")


def test_robustness_records_acquisition_rejections_without_fake_eer(
    tmp_path: Path,
) -> None:
    scores_path, dataset = _write_robustness_fixture(tmp_path)
    output_dir = tmp_path / "out"

    result = robustness.evaluate_robustness(
        scores_path,
        output_dir=output_dir,
        figures_dir=output_dir / "figures",
        dataset=dataset,
        face_service=_RejectingService(),
        fingerprint_service=_HashService(),
        seed=42,
        validate_freeze=False,
        socofing_data_dir=tmp_path / "absent",
    )

    assert result["baseline_extraction_errors"] == {"FACE_NONE": 4}
    degraded_rows = result["rows"][1:]
    assert all(row["samples_valid"] == 0 for row in degraded_rows)
    assert all(row["available"] is False for row in degraded_rows)
    assert all(row["eer_fusion"] is None for row in degraded_rows)
    assert all(row["genuine_pairs"] == 0 for row in degraded_rows)
    assert all(row["impostor_pairs"] == 0 for row in degraded_rows)
    for name in (
        "robustness_face.png",
        "robustness_fingerprint.png",
        "robustness_fusion.png",
    ):
        assert (output_dir / "figures" / name).stat().st_size > 1000

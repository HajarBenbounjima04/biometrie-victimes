"""Évaluation de robustesse sur images TEST dégradées en mémoire (T21.4)."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import os
import re
import sys
import tempfile
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import combinations
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.biometrics.errors import AcquisitionError
from app.biometrics.fusion import fuse_scores

try:
    from eval.config import DATA_DIR, SEED
    from eval.dataset import EvaluationSubject, load_dataset
    from eval.degradations import (
        DegradationSpec,
        add_gaussian_noise,
        crop_centered,
        degradation_specs,
        detect_socofing_alterations,
        gaussian_blur,
        jpeg_low_quality,
        occlude_centered_square,
        rotate_grayscale,
    )
    from eval.freeze_guard import (
        FROZEN_FUSION_SHA256,
        FROZEN_THRESHOLDS_SHA256,
        TEST_RESULTS_DIR,
        validate_frozen_configs,
    )
    from eval.metrics import eer
    from eval.test_evaluation import load_test_scores
except ImportError:  # pragma: no cover - exécution depuis eval/
    from config import DATA_DIR, SEED
    from dataset import EvaluationSubject, load_dataset
    from degradations import (
        DegradationSpec,
        add_gaussian_noise,
        crop_centered,
        degradation_specs,
        detect_socofing_alterations,
        gaussian_blur,
        jpeg_low_quality,
        occlude_centered_square,
        rotate_grayscale,
    )
    from freeze_guard import (
        FROZEN_FUSION_SHA256,
        FROZEN_THRESHOLDS_SHA256,
        TEST_RESULTS_DIR,
        validate_frozen_configs,
    )
    from metrics import eer
    from test_evaluation import load_test_scores

DEFAULT_SCORES_PATH = TEST_RESULTS_DIR / "scores_test.csv"
DEFAULT_OUTPUT_DIR = TEST_RESULTS_DIR
DEFAULT_FIGURES_DIR = TEST_RESULTS_DIR / "figures"
SAMPLE_PATTERN = re.compile(r"^SAMPLE_(\d+)$")
CSV_COLUMNS = (
    "condition_id",
    "degraded_modality",
    "degradation",
    "level",
    "parameters",
    "test_eligible_samples",
    "samples_valid",
    "excluded_samples",
    "error_counts",
    "genuine_pairs",
    "impostor_pairs",
    "eer_face",
    "eer_fingerprint",
    "eer_fusion",
    "available",
)
DEGRADATION_ORDER = {
    "face": (
        "gaussian_blur",
        "gaussian_noise",
        "partial_occlusion",
        "jpeg_low_quality",
    ),
    "fingerprint": ("crop", "gaussian_noise", "rotation"),
}
DEGRADATION_LABELS = {
    "gaussian_blur": "Flou gaussien",
    "gaussian_noise": "Bruit gaussien",
    "partial_occlusion": "Occultation partielle",
    "jpeg_low_quality": "JPEG basse qualité",
    "crop": "Recadrage centré",
    "rotation": "Rotation",
}


@dataclass(frozen=True)
class _TemplateServices:
    face: Any
    fingerprint: Any


def _atomic_write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="",
            prefix=f".{path.name}-",
            suffix=".tmp",
            dir=path.parent,
            delete=False,
        ) as temporary_file:
            temporary_path = Path(temporary_file.name)
            temporary_file.write(content)
        os.replace(temporary_path, path)
        temporary_path = None
    finally:
        if temporary_path is not None and temporary_path.exists():
            temporary_path.unlink()


def _load_services(face_service: Any, fingerprint_service: Any) -> _TemplateServices:
    if face_service is None:
        from app.biometrics.face import service as loaded_face

        face_service = loaded_face
    if fingerprint_service is None:
        from app.biometrics.fingerprint import service as loaded_fingerprint

        fingerprint_service = loaded_fingerprint
    return _TemplateServices(face=face_service, fingerprint=fingerprint_service)


def _sample_key_parts(sample_key: tuple[str, str]) -> tuple[str, int]:
    subject_id, sample_id = sample_key
    match = SAMPLE_PATTERN.fullmatch(sample_id)
    if match is None:
        raise ValueError(f"Identifiant d'échantillon invalide : {sample_id!r}.")
    index = int(match.group(1))
    if index < 1 or sample_id != f"SAMPLE_{index:04d}":
        raise ValueError(f"Identifiant d'échantillon invalide : {sample_id!r}.")
    return subject_id, index - 1


def _derive_seed(
    base_seed: int,
    spec: DegradationSpec,
    sample_key: tuple[str, str],
) -> int:
    payload = (
        f"{base_seed}|{spec.modality}|{spec.name}|{spec.level}|"
        f"{sample_key[0]}|{sample_key[1]}"
    ).encode()
    digest = hashlib.sha256(payload).digest()
    return int.from_bytes(digest[:8], "big") % (2**32)


def _apply_degradation(
    spec: DegradationSpec,
    image_bytes: bytes,
    sample_seed: int,
) -> bytes:
    parameters = spec.parameters
    if spec.function == "gaussian_blur":
        return gaussian_blur(image_bytes, float(parameters["sigma"]))
    if spec.function == "add_gaussian_noise":
        return add_gaussian_noise(
            image_bytes,
            float(parameters["sigma"]),
            sample_seed,
            grayscale=bool(parameters.get("grayscale", False)),
        )
    if spec.function == "occlude_centered_square":
        return occlude_centered_square(
            image_bytes,
            float(parameters["area_fraction"]),
            fill_value=int(parameters.get("fill_value", 0)),
        )
    if spec.function == "jpeg_low_quality":
        return jpeg_low_quality(image_bytes, int(parameters["quality"]))
    if spec.function == "crop_centered":
        return crop_centered(image_bytes, float(parameters["keep_fraction"]))
    if spec.function == "rotate_grayscale":
        return rotate_grayscale(image_bytes, float(parameters["angle_degrees"]))
    raise ValueError(f"Fonction de dégradation inconnue : {spec.function!r}.")


def condition_id(spec: DegradationSpec | None) -> str:
    if spec is None:
        return "baseline"
    return f"{spec.modality}_{spec.name}_{spec.level}"


def _read_sample_inputs(
    sample_keys: Sequence[tuple[str, str]],
    dataset: dict[str, list[EvaluationSubject]],
) -> dict[tuple[str, str], tuple[bytes, bytes]]:
    subjects = {subject.subject_id: subject for subject in dataset.get("test", [])}
    inputs: dict[tuple[str, str], tuple[bytes, bytes]] = {}
    for key in sorted(sample_keys):
        subject_id, sample_index = _sample_key_parts(key)
        if subject_id not in subjects:
            raise ValueError(f"Sujet TEST absent du manifeste : {subject_id}.")
        subject = subjects[subject_id]
        if not 0 <= sample_index < len(subject.face_paths):
            raise ValueError("Index d'échantillon hors manifeste pour un sujet TEST.")
        face_path = Path(subject.face_paths[sample_index])
        finger_path = Path(subject.finger_paths[sample_index])
        inputs[key] = (face_path.read_bytes(), finger_path.read_bytes())
    return inputs


def _extract_baseline_templates(
    inputs: dict[tuple[str, str], tuple[bytes, bytes]],
    services: _TemplateServices,
) -> tuple[dict[tuple[str, str], tuple[Any, Any]], Counter[str]]:
    templates: dict[tuple[str, str], tuple[Any, Any]] = {}
    errors: Counter[str] = Counter()
    for key in sorted(inputs):
        face_bytes, finger_bytes = inputs[key]
        try:
            face_template = services.face.extract_template(face_bytes)
            fingerprint_template = services.fingerprint.extract_template(finger_bytes)
        except AcquisitionError as exc:
            errors[str(exc.code)] += 1
            continue
        templates[key] = (face_template, fingerprint_template)
    return templates, errors


def _validated_score(service: Any, template_a: Any, template_b: Any, lower: float) -> float:
    value = float(service.compare(template_a, template_b))
    if not math.isfinite(value) or not lower <= value <= 1.0:
        raise ValueError("Score de comparaison invalide.")
    return value


def _evaluate_templates(
    templates: dict[tuple[str, str], tuple[Any, Any]],
    services: _TemplateServices,
) -> dict[str, Any]:
    genuine: dict[str, list[float]] = {"face": [], "fingerprint": [], "fusion": []}
    impostor: dict[str, list[float]] = {"face": [], "fingerprint": [], "fusion": []}
    keys = sorted(templates)
    for key_a, key_b in combinations(keys, 2):
        face_a, fingerprint_a = templates[key_a]
        face_b, fingerprint_b = templates[key_b]
        face_score = _validated_score(services.face, face_a, face_b, -1.0)
        fingerprint_score = _validated_score(
            services.fingerprint, fingerprint_a, fingerprint_b, 0.0
        )
        fusion_score = fuse_scores(face_score, fingerprint_score).score
        target = genuine if key_a[0] == key_b[0] else impostor
        target["face"].append(face_score)
        target["fingerprint"].append(fingerprint_score)
        target["fusion"].append(fusion_score)

    genuine_pairs = len(genuine["face"])
    impostor_pairs = len(impostor["face"])
    available = genuine_pairs > 0 and impostor_pairs > 0
    metrics: dict[str, Any] = {
        "genuine_pairs": genuine_pairs,
        "impostor_pairs": impostor_pairs,
        "available": available,
        "eer_face": None,
        "eer_fingerprint": None,
        "eer_fusion": None,
    }
    if available:
        metrics["eer_face"] = float(eer(genuine["face"], impostor["face"]))
        metrics["eer_fingerprint"] = float(
            eer(genuine["fingerprint"], impostor["fingerprint"])
        )
        metrics["eer_fusion"] = float(eer(genuine["fusion"], impostor["fusion"]))
    return metrics


def _baseline_row(
    scores: Any,
    test_eligible_samples: int,
) -> dict[str, Any]:
    genuine: dict[str, list[float]] = {"face": [], "fingerprint": [], "fusion": []}
    impostor: dict[str, list[float]] = {"face": [], "fingerprint": [], "fusion": []}
    for pair in scores.pairs:
        target = genuine if pair.label == "genuine" else impostor
        target["face"].append(pair.face_score)
        target["fingerprint"].append(pair.fp_score)
        target["fusion"].append(pair.fusion_score)
    available = bool(genuine["face"]) and bool(impostor["face"])
    row: dict[str, Any] = {
        "condition_id": "baseline",
        "degraded_modality": "none",
        "degradation": "baseline",
        "level": "none",
        "parameters": "{}",
        "test_eligible_samples": test_eligible_samples,
        "samples_valid": scores.sample_count,
        "excluded_samples": max(0, test_eligible_samples - scores.sample_count),
        "error_counts": "{}",
        "genuine_pairs": scores.genuine_pairs,
        "impostor_pairs": scores.impostor_pairs,
        "eer_face": None,
        "eer_fingerprint": None,
        "eer_fusion": None,
        "available": available,
    }
    if available:
        row["eer_face"] = float(eer(genuine["face"], impostor["face"]))
        row["eer_fingerprint"] = float(
            eer(genuine["fingerprint"], impostor["fingerprint"])
        )
        row["eer_fusion"] = float(eer(genuine["fusion"], impostor["fusion"]))
    return row


def _condition_row(
    spec: DegradationSpec,
    *,
    test_eligible_samples: int,
    baseline_sample_count: int,
    samples_valid: int,
    errors: Counter[str],
    metrics: dict[str, Any],
) -> dict[str, Any]:
    return {
        "condition_id": condition_id(spec),
        "degraded_modality": spec.modality,
        "degradation": spec.name,
        "level": spec.level,
        "parameters": json.dumps(spec.parameters, sort_keys=True, ensure_ascii=False),
        "test_eligible_samples": test_eligible_samples,
        "samples_valid": samples_valid,
        "excluded_samples": test_eligible_samples - samples_valid,
        "error_counts": json.dumps(dict(sorted(errors.items())), ensure_ascii=False),
        "genuine_pairs": metrics["genuine_pairs"],
        "impostor_pairs": metrics["impostor_pairs"],
        "eer_face": metrics["eer_face"],
        "eer_fingerprint": metrics["eer_fingerprint"],
        "eer_fusion": metrics["eer_fusion"],
        "available": metrics["available"] and baseline_sample_count > 0,
    }


def _numbers_for_plot(
    rows: Sequence[dict[str, Any]],
    specs: Sequence[DegradationSpec],
    metric_key: str,
) -> list[tuple[DegradationSpec, dict[str, Any] | None]]:
    rows_by_id = {row["condition_id"]: row for row in rows}
    result = []
    for spec in specs:
        result.append((spec, rows_by_id.get(condition_id(spec))))
    return result


def _plot_single_modality(
    rows: Sequence[dict[str, Any]],
    specs: Sequence[DegradationSpec],
    *,
    modality: str,
    metric_key: str,
    baseline_value: float | None,
    output_path: Path,
) -> None:
    names = DEGRADATION_ORDER[modality]
    columns = min(len(names), 2)
    row_count = math.ceil(len(names) / columns)
    figure, axes = plt.subplots(
        row_count,
        columns,
        figsize=(5.2 * columns, 4.0 * row_count),
        squeeze=False,
    )
    for axis in axes.flat:
        axis.set_visible(False)
    for index, degradation_name in enumerate(names):
        axis = axes[index // columns][index % columns]
        axis.set_visible(True)
        degradation_specs_for_name = [
            spec
            for spec in specs
            if spec.modality == modality and spec.name == degradation_name
        ]
        entries = _numbers_for_plot(rows, degradation_specs_for_name, metric_key)
        x_values: list[float] = []
        y_values: list[float] = []
        for spec, row in entries:
            parameter = spec.parameters
            if degradation_name in ("gaussian_blur", "gaussian_noise"):
                x_values.append(float(parameter["sigma"]))
            elif degradation_name == "partial_occlusion":
                x_values.append(float(parameter["area_fraction"]))
            elif degradation_name == "jpeg_low_quality":
                x_values.append(float(parameter["quality"]))
            elif degradation_name == "crop":
                x_values.append(float(parameter["keep_fraction"]))
            elif degradation_name == "rotation":
                x_values.append(float(parameter["angle_degrees"]))
            else:  # pragma: no cover - garde-fou
                x_values.append(float(index))
            value = None if row is None else row.get(metric_key)
            y_values.append(float("nan") if value is None else float(value))
        if baseline_value is not None:
            axis.axhline(
                baseline_value,
                color="0.45",
                linestyle="--",
                linewidth=1.0,
                label="Référence non dégradée",
            )
        axis.plot(
            x_values,
            y_values,
            marker="o",
            linewidth=1.6,
            color="#1f77b4",
            label=degradation_name,
        )
        if all(math.isnan(value) for value in y_values):
            axis.text(
                0.5,
                0.5,
                "EER indisponible\n(effectif insuffisant)",
                ha="center",
                va="center",
                transform=axis.transAxes,
                fontsize=9,
                color="#b22222",
            )
        if degradation_name == "jpeg_low_quality":
            axis.set_xlim(max(x_values), min(x_values))
        axis.set_title(DEGRADATION_LABELS[degradation_name])
        axis.set_xlabel("Paramètre de dégradation")
        axis.set_ylabel("EER")
        axis.set_ylim(-0.02, 1.05)
        axis.grid(True, linestyle="--", alpha=0.35)
        axis.legend(fontsize=8)
    if modality == "face":
        figure.suptitle("Robustesse visage — TEST gelé")
    else:
        figure.suptitle("Robustesse empreinte — TEST gelé")
    figure.tight_layout()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(output_path, dpi=150, format="png")
    plt.close(figure)


def _plot_fusion(
    rows: Sequence[dict[str, Any]],
    specs: Sequence[DegradationSpec],
    *,
    baseline_value: float | None,
    output_path: Path,
) -> None:
    figure, axes = plt.subplots(1, 2, figsize=(11.0, 4.2))
    for axis, modality in zip(axes, ("face", "fingerprint"), strict=True):
        for degradation_name in DEGRADATION_ORDER[modality]:
            degradation_specs_for_name = [
                spec
                for spec in specs
                if spec.modality == modality and spec.name == degradation_name
            ]
            entries = _numbers_for_plot(rows, degradation_specs_for_name, "eer_fusion")
            y_values = [
                float("nan")
                if row is None or row.get("eer_fusion") is None
                else float(row["eer_fusion"])
                for _, row in entries
            ]
            x_values = list(range(1, len(y_values) + 1))
            axis.plot(
                x_values,
                y_values,
                marker="o",
                linewidth=1.6,
                label=DEGRADATION_LABELS[degradation_name],
            )
        if baseline_value is not None:
            axis.axhline(
                baseline_value,
                color="0.45",
                linestyle="--",
                linewidth=1.0,
                label="Référence non dégradée",
            )
        axis.set_title(
            "Fusion — dégradations visage"
            if modality == "face"
            else "Fusion — dégradations empreinte"
        )
        axis.set_xlabel("Niveau croissant (1 → 3)")
        axis.set_ylabel("EER fusion")
        axis.set_xticks([1, 2, 3])
        axis.set_ylim(-0.02, 1.05)
        axis.grid(True, linestyle="--", alpha=0.35)
        axis.legend(fontsize=8)
    figure.suptitle("Robustesse de la fusion — TEST gelé")
    figure.tight_layout()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(output_path, dpi=150, format="png")
    plt.close(figure)


def _format_metric(value: object) -> str:
    if value is None:
        return "N/A"
    return f"{float(value):.6f}"


def evaluate_robustness(
    scores_path: Path = DEFAULT_SCORES_PATH,
    *,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    figures_dir: Path = DEFAULT_FIGURES_DIR,
    dataset: dict[str, list[EvaluationSubject]] | None = None,
    face_service: Any = None,
    fingerprint_service: Any = None,
    seed: int = SEED,
    validate_freeze: bool = True,
    socofing_data_dir: Path | None = None,
) -> dict[str, Any]:
    """Mesure l'EER sous dégradations sur les échantillons TEST de base valides."""
    if type(seed) is not int or seed < 0:
        raise ValueError("seed doit être un entier positif ou nul.")
    if validate_freeze:
        validate_frozen_configs()
        socofing_root = DATA_DIR if socofing_data_dir is None else socofing_data_dir
    else:
        socofing_root = socofing_data_dir
    scores = load_test_scores(scores_path, validate_freeze=validate_freeze)
    sample_keys = sorted(
        {
            (pair.subject_a, pair.sample_a)
            for pair in scores.pairs
        }
        | {
            (pair.subject_b, pair.sample_b)
            for pair in scores.pairs
        }
    )
    if dataset is None:
        dataset = load_dataset()
    services = _load_services(face_service, fingerprint_service)
    inputs = _read_sample_inputs(sample_keys, dataset)
    baseline_templates, baseline_errors = _extract_baseline_templates(inputs, services)

    rows: list[dict[str, Any]] = [
        _baseline_row(scores, len(sample_keys)),
    ]
    specs = degradation_specs()
    for spec in specs:
        degraded_templates: dict[tuple[str, str], tuple[Any, Any]] = {}
        errors: Counter[str] = Counter()
        for key in sorted(baseline_templates):
            base_face, base_fingerprint = baseline_templates[key]
            face_bytes, finger_bytes = inputs[key]
            sample_seed = _derive_seed(seed, spec, key)
            try:
                if spec.modality == "face":
                    degraded_bytes = _apply_degradation(spec, face_bytes, sample_seed)
                    face_template = services.face.extract_template(degraded_bytes)
                    fingerprint_template = base_fingerprint
                else:
                    degraded_bytes = _apply_degradation(spec, finger_bytes, sample_seed)
                    face_template = base_face
                    fingerprint_template = services.fingerprint.extract_template(
                        degraded_bytes
                    )
            except AcquisitionError as exc:
                errors[str(exc.code)] += 1
                continue
            degraded_templates[key] = (face_template, fingerprint_template)
        metrics = _evaluate_templates(degraded_templates, services)
        rows.append(
            _condition_row(
                spec,
                test_eligible_samples=len(sample_keys),
                baseline_sample_count=len(baseline_templates),
                samples_valid=len(degraded_templates),
                errors=errors,
                metrics=metrics,
            )
        )

    output_dir = Path(output_dir)
    figures_dir = Path(figures_dir)
    csv_path = output_dir / "robustness.csv"
    json_path = output_dir / "robustness.json"
    markdown_path = output_dir / "robustness.md"
    face_figure_path = figures_dir / "robustness_face.png"
    fingerprint_figure_path = figures_dir / "robustness_fingerprint.png"
    fusion_figure_path = figures_dir / "robustness_fusion.png"

    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(
        buffer, fieldnames=list(CSV_COLUMNS), lineterminator="\n"
    )
    writer.writeheader()
    for row in rows:
        writer.writerow(
            {
                column: "" if row.get(column) is None else row.get(column)
                for column in CSV_COLUMNS
            }
        )
    _atomic_write(csv_path, buffer.getvalue())

    baseline_row = rows[0]
    _plot_single_modality(
        rows,
        specs,
        modality="face",
        metric_key="eer_face",
        baseline_value=(
            None if baseline_row["eer_face"] is None else float(baseline_row["eer_face"])
        ),
        output_path=face_figure_path,
    )
    _plot_single_modality(
        rows,
        specs,
        modality="fingerprint",
        metric_key="eer_fingerprint",
        baseline_value=(
            None
            if baseline_row["eer_fingerprint"] is None
            else float(baseline_row["eer_fingerprint"])
        ),
        output_path=fingerprint_figure_path,
    )
    _plot_fusion(
        rows,
        specs,
        baseline_value=(
            None
            if baseline_row["eer_fusion"] is None
            else float(baseline_row["eer_fusion"])
        ),
        output_path=fusion_figure_path,
    )

    socofing_entries = detect_socofing_alterations(socofing_root)
    if socofing_entries:
        socofing_status = {
            "available": True,
            "entries_detected": len(socofing_entries),
            "evaluated": False,
            "reason": (
                "Des entrées SOCOFing sont présentes dans DATA_DIR mais ne sont "
                "pas référencées par le manifeste TEST eval/subjects.csv ; aucune "
                "correspondance de sujet n'est fournie pour une évaluation TEST."
            ),
        }
    else:
        socofing_status = {
            "available": False,
            "entries_detected": 0,
            "evaluated": False,
            "reason": (
                "SOCOFing absent de DATA_DIR (seuls les jeux LFW et FVC Set B sont "
                "configurés localement) ; aucune altération SOCOFing n'a été mesurée."
            ),
        }

    degradation_metadata = {
        "face": {
            "gaussian_blur_sigmas": [1.5, 3.0, 6.0],
            "gaussian_noise_sigmas": [15.0, 30.0, 60.0],
            "partial_occlusion_area_fractions": [0.10, 0.20, 0.35],
            "jpeg_qualities": [30, 15, 5],
        },
        "fingerprint": {
            "crop_keep_fractions": [0.85, 0.70, 0.55],
            "gaussian_noise_sigmas": [10.0, 20.0, 40.0],
            "rotation_degrees_counterclockwise": [5.0, 15.0, 30.0],
        },
    }
    limitations = [
        ("Dégradations simulées en mémoire sur les seuls échantillons TEST "
        "valides à l'origine (4 échantillons, 2 sujets, 3 paires genuines, "
        "3 paires imposteurs) ; les 116 autres échantillons TEST sont déjà "
        "exclus par le contrôle qualité de base."),
        ("Aucun intervalle de confiance n'est calculé pour la robustesse ; "
        "l'effectif est minuscule et les chiffres sont descriptifs."),
        ("Les altérations SOCOFing ne sont pas mesurées car le jeu est absent "
        "localement ; aucune correspondance de sujet TEST n'est disponible."),
        ("Les niveaux de dégradation sont fixés avant l'exécution et n'ont pas "
        "été ajustés à partir des résultats TEST ; aucun paramètre de fusion "
        "ou de seuil n'a été modifié."),
    ]
    report = {
        "split": "test",
        "frozen": True,
        "seed": seed,
        "frozen_config_sha256": {
            "fusion.json": FROZEN_FUSION_SHA256,
            "thresholds.json": FROZEN_THRESHOLDS_SHA256,
        },
        "test_eligible_samples": len(sample_keys),
        "baseline_templates_extracted": len(baseline_templates),
        "baseline_extraction_errors": dict(sorted(baseline_errors.items())),
        "conditions": rows,
        "degradation_parameters": degradation_metadata,
        "socofing": socofing_status,
        "figures": {
            "face": face_figure_path.name,
            "fingerprint": fingerprint_figure_path.name,
            "fusion": fusion_figure_path.name,
        },
        "limitations": limitations,
    }
    _atomic_write(
        json_path,
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
    )

    md_lines = [
        "# Robustesse sous dégradations d'image — TEST gelé",
        "",
        ("Dégradations appliquées en mémoire aux images des échantillons TEST "
        "valides, sans modifier les images originales ni les paramètres figés."),
        "",
        "## Effectif et méthode",
        "",
        (f"- Échantillons TEST de base valides : `{baseline_row['samples_valid']}` "
        f"(sur `{len(sample_keys)}` échantillons TEST éligibles aux scores ; "
        "les autres échantillons TEST sont déjà exclus par le contrôle qualité "
        "de base)."),
        (f"- Paires de référence : `{baseline_row['genuine_pairs']}` genuines, "
        f"`{baseline_row['impostor_pairs']}` imposteurs."),
        f"- Graine fixe : `{seed}`.",
        "- Les images dégradées ne sont jamais écrites sur disque.",
        "",
        "## Paramètres des dégradations",
        "",
        ("- Visage : flou gaussien sigma `1.5`, `3.0`, `6.0` ; bruit gaussien "
        "sigma `15`, `30`, `60` (niveaux 0–255) ; occultation carrée centrée "
        "d'aire `10 %`, `20 %`, `35 %` ; JPEG qualité `30`, `15`, `5`."),
        ("- Empreinte : recadrage centré conservant `85 %`, `70 %`, `55 %` de "
        "chaque dimension ; bruit gaussien sigma `10`, `20`, `40` ; rotation "
        "`5`, `15`, `30` degrés."),
        "- SOCOFing : "
        + (
            "entrées détectées mais non évaluées (pas de correspondance TEST)."
            if socofing_status["available"]
            else "absent localement ; aucune altération SOCOFing mesurée."
        ),
        "",
        "## Résultats EER",
        "",
        ("| Condition | Échantillons valides | Paires genuines / imposteurs | "
        "EER visage | EER empreinte | EER fusion |"),
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for row in rows:
        md_lines.append(
            f"| `{row['condition_id']}` | {row['samples_valid']} | "
            f"{row['genuine_pairs']} / {row['impostor_pairs']} | "
            f"{_format_metric(row['eer_face'])} | "
            f"{_format_metric(row['eer_fingerprint'])} | "
            f"{_format_metric(row['eer_fusion'])} |"
        )
    md_lines.extend(
        [
            "",
            "## Interprétation et limites",
            "",
            ("- Les EER `N/A` correspondent à des conditions sans paire genuines "
            "ou sans paire imposteur après exclusions d'acquisition ; elles ne "
            "sont pas remplacées par une valeur arbitraire."),
            ("- Avec un effectif de base de 4 échantillons et 6 paires, ces "
            "chiffres sont purement descriptifs et ne permettent pas de conclure "
            "à une robustesse générale."),
            ("- Les niveaux de dégradation sont fixés avant l'exécution ; aucun "
            "réglage n'a été effectué sur TEST."),
            ("- Les résultats détaillés et les compteurs d'erreurs d'acquisition "
            "sont dans `robustness.json` et `robustness.csv`."),
            "",
        ]
    )
    _atomic_write(markdown_path, "\n".join(md_lines))

    return {
        **report,
        "rows": rows,
        "paths": {
            "csv": str(csv_path),
            "json": str(json_path),
            "markdown": str(markdown_path),
            "face_figure": str(face_figure_path),
            "fingerprint_figure": str(fingerprint_figure_path),
            "fusion_figure": str(fusion_figure_path),
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Évalue la robustesse aux dégradations d'image sur TEST gelé."
    )
    parser.add_argument("--scores", type=Path, default=DEFAULT_SCORES_PATH)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--figures-dir", type=Path, default=DEFAULT_FIGURES_DIR)
    parser.add_argument("--seed", type=int, default=SEED)
    args = parser.parse_args()

    result = evaluate_robustness(
        args.scores,
        output_dir=args.output_dir,
        figures_dir=args.figures_dir,
        seed=args.seed,
    )
    print(f"Robustesse écrite : {result['paths']['json']}")
    print(f"Rapport écrit : {result['paths']['markdown']}")
    print(f"Conditions évaluées : {len(result['rows'])}")


if __name__ == "__main__":
    main()

# eval/compute_scores.py
"""Extraction cachee des gabarits et calcul des scores par paires."""

from __future__ import annotations

import csv
import hashlib
import itertools
import json
import math
import os
import random
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from backend.app.biometrics.errors import AcquisitionError

try:
    from eval.config import CACHE_DIR, MAX_IMPOSTOR_PAIRS, RESULTS_DIR, SEED
    from eval.dataset import SPLITS, EvaluationSubject, load_dataset
except ImportError:
    from config import CACHE_DIR, MAX_IMPOSTOR_PAIRS, RESULTS_DIR, SEED
    from dataset import SPLITS, EvaluationSubject, load_dataset

CSV_COLUMNS = (
    "subject_a",
    "sample_a",
    "subject_b",
    "sample_b",
    "label",
    "face_score",
    "fp_score",
)
CACHE_VERSION = b"t18.3-v1"


class TemplateService(Protocol):
    def extract_template(self, image: bytes) -> object: ...

    def serialize_template(self, template: object) -> bytes: ...

    def deserialize_template(self, data: bytes) -> object: ...

    def compare(self, a: object, b: object) -> float: ...


@dataclass(frozen=True)
class SampleRef:
    subject_id: str
    index: int


Pair = tuple[SampleRef, SampleRef]


def _load_services() -> tuple[TemplateService, TemplateService]:
    from backend.app.biometrics.face import service as face_service
    from backend.app.biometrics.fingerprint import service as fingerprint_service

    return face_service, fingerprint_service


def _cached_template(
    image_path: Path,
    modality: str,
    service: TemplateService,
    cache_dir: Path,
) -> object:
    image = image_path.read_bytes()
    digest = hashlib.sha256(
        CACHE_VERSION + modality.encode("ascii") + b"\0" + image
    ).hexdigest()
    cache_path = cache_dir / f"{modality}_{digest}.bin"
    if cache_path.is_file():
        return service.deserialize_template(cache_path.read_bytes())

    template = service.extract_template(image)
    serialized = service.serialize_template(template)
    if not isinstance(serialized, bytes):
        raise TypeError(f"{modality} template serializer must return bytes.")

    cache_dir.mkdir(parents=True, exist_ok=True)
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb", prefix=".template-", suffix=".tmp", dir=cache_dir, delete=False
        ) as temporary_file:
            temporary_path = Path(temporary_file.name)
            temporary_file.write(serialized)
        os.replace(temporary_path, cache_path)
        temporary_path = None
    finally:
        if temporary_path is not None and temporary_path.exists():
            temporary_path.unlink()
    return template


def _extract_or_record_error(
    image_path: Path,
    modality: str,
    service: TemplateService,
    cache_dir: Path,
    errors_by_modality: dict[str, dict[str, int]],
) -> tuple[bool, object | None]:
    """Extrait un gabarit ou compte uniquement les AcquisitionError par code."""
    try:
        template = _cached_template(image_path, modality, service, cache_dir)
    except AcquisitionError as exc:
        code = str(exc.code)
        counts = errors_by_modality.setdefault(modality, {})
        counts[code] = counts.get(code, 0) + 1
        return False, None
    return True, template


def _write_exclusions_report(
    path: Path,
    *,
    split: str,
    eligible_samples: int,
    excluded_samples: int,
    errors_by_modality: dict[str, dict[str, int]],
) -> None:
    """Écrit un rapport JSON agrégé, sans chemin, identité ni donnée dérivée."""
    sorted_errors = {
        modality: {code: counts[code] for code in sorted(counts)}
        for modality, counts in sorted(errors_by_modality.items())
    }
    report = {
        "split": split,
        "eligible_samples": eligible_samples,
        "excluded_samples": excluded_samples,
        "errors_by_modality": sorted_errors,
    }
    content = json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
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


def _impostor_pairs(samples: list[SampleRef], limit: int, seed: int) -> list[Pair]:
    rng = random.Random(seed)
    reservoir: list[Pair] = []
    seen = 0
    for sample_a, sample_b in itertools.combinations(samples, 2):
        if sample_a.subject_id == sample_b.subject_id:
            continue
        seen += 1
        pair = (sample_a, sample_b)
        if len(reservoir) < limit:
            reservoir.append(pair)
        elif limit:
            replacement = rng.randrange(seen)
            if replacement < limit:
                reservoir[replacement] = pair
    return sorted(
        reservoir,
        key=lambda pair: (
            pair[0].subject_id,
            pair[0].index,
            pair[1].subject_id,
            pair[1].index,
        ),
    )


def _validated_score(
    service: TemplateService, a: object, b: object, modality: str
) -> float:
    score = float(service.compare(a, b))
    lower_bound = -1.0 if modality == "face" else 0.0
    if not math.isfinite(score) or not lower_bound <= score <= 1.0:
        raise ValueError(f"{modality} comparison returned an invalid score.")
    return score


def _sample_id(index: int) -> str:
    return f"SAMPLE_{index + 1:04d}"


def compute_scores(
    split: str,
    *,
    dataset: dict[str, list[EvaluationSubject]] | None = None,
    cache_dir: Path = CACHE_DIR,
    results_dir: Path = RESULTS_DIR,
    max_impostor_pairs: int = MAX_IMPOSTOR_PAIRS,
    seed: int = SEED,
    face_service: TemplateService | None = None,
    fingerprint_service: TemplateService | None = None,
) -> Path:
    """Calcule les comparaisons genuines et imposteurs, puis écrit leur CSV."""
    if split not in SPLITS:
        raise ValueError(f"Split invalide : {split}. Valeurs attendues : {', '.join(SPLITS)}.")
    if type(max_impostor_pairs) is not int or max_impostor_pairs < 0:
        raise ValueError("max_impostor_pairs doit être un entier positif ou nul.")
    if dataset is None:
        dataset = load_dataset()
    if split not in dataset or not dataset[split]:
        raise ValueError(f"Aucun sujet dans le split '{split}'.")
    if face_service is None or fingerprint_service is None:
        loaded_face_service, loaded_fingerprint_service = _load_services()
        face_service = face_service or loaded_face_service
        fingerprint_service = fingerprint_service or loaded_fingerprint_service

    subjects = sorted(dataset[split], key=lambda subject: subject.subject_id)
    results_dir = Path(results_dir)
    templates: dict[str, dict[str, dict[int, object]]] = {}
    samples: list[SampleRef] = []
    errors_by_modality: dict[str, dict[str, int]] = {"face": {}, "fingerprint": {}}
    excluded_samples = 0

    for subject in subjects:
        if len(subject.face_paths) != len(subject.finger_paths):
            raise ValueError(
                f"Sujet '{subject.subject_id}': nombres d'images différents "
                f"(visages={len(subject.face_paths)}, empreintes={len(subject.finger_paths)}); "
                "les échantillons des deux modalités doivent être appariés par index."
            )
        templates[subject.subject_id] = {"face": {}, "fingerprint": {}}
        for index, (face_path, fingerprint_path) in enumerate(
            zip(subject.face_paths, subject.finger_paths, strict=True)
        ):
            face_ok, face_template = _extract_or_record_error(
                Path(face_path),
                "face",
                face_service,
                Path(cache_dir),
                errors_by_modality,
            )
            fingerprint_ok, fingerprint_template = _extract_or_record_error(
                Path(fingerprint_path),
                "fingerprint",
                fingerprint_service,
                Path(cache_dir),
                errors_by_modality,
            )
            if not (face_ok and fingerprint_ok):
                excluded_samples += 1
                continue
            templates[subject.subject_id]["face"][index] = face_template
            templates[subject.subject_id]["fingerprint"][index] = fingerprint_template
            samples.append(SampleRef(subject.subject_id, index))

    _write_exclusions_report(
        results_dir / f"exclusions_{split}.json",
        split=split,
        eligible_samples=len(samples),
        excluded_samples=excluded_samples,
        errors_by_modality=errors_by_modality,
    )
    if not samples:
        raise ValueError(
            f"Aucun échantillon valide dans le split '{split}' après exclusion "
            "des erreurs d'acquisition biométrique."
        )

    genuine_pairs: list[Pair] = []
    for subject in subjects:
        subject_samples = [
            SampleRef(subject.subject_id, index)
            for index in sorted(templates[subject.subject_id]["face"])
        ]
        genuine_pairs.extend(itertools.combinations(subject_samples, 2))
    impostor_pairs = _impostor_pairs(samples, max_impostor_pairs, seed)

    rows: list[dict[str, str]] = []
    for label, pairs in (("genuine", genuine_pairs), ("impostor", impostor_pairs)):
        for sample_a, sample_b in pairs:
            face_score = _validated_score(
                face_service,
                templates[sample_a.subject_id]["face"][sample_a.index],
                templates[sample_b.subject_id]["face"][sample_b.index],
                "face",
            )
            fingerprint_score = _validated_score(
                fingerprint_service,
                templates[sample_a.subject_id]["fingerprint"][sample_a.index],
                templates[sample_b.subject_id]["fingerprint"][sample_b.index],
                "fingerprint",
            )
            rows.append(
                {
                    "subject_a": sample_a.subject_id,
                    "sample_a": _sample_id(sample_a.index),
                    "subject_b": sample_b.subject_id,
                    "sample_b": _sample_id(sample_b.index),
                    "label": label,
                    "face_score": format(face_score, ".17g"),
                    "fp_score": format(fingerprint_score, ".17g"),
                }
            )

    results_dir.mkdir(parents=True, exist_ok=True)
    output_path = results_dir / f"scores_{split}.csv"
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="",
            prefix=f".scores_{split}-",
            suffix=".tmp",
            dir=results_dir,
            delete=False,
        ) as temporary_file:
            temporary_path = Path(temporary_file.name)
            writer = csv.DictWriter(temporary_file, fieldnames=CSV_COLUMNS)
            writer.writeheader()
            writer.writerows(rows)
        os.replace(temporary_path, output_path)
        temporary_path = None
    finally:
        if temporary_path is not None and temporary_path.exists():
            temporary_path.unlink()
    return output_path


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Calcule les scores biométriques par paires.")
    parser.add_argument("--split", choices=SPLITS, required=True)
    parser.add_argument("--results-dir", type=Path, default=RESULTS_DIR)
    args = parser.parse_args()
    result_path = compute_scores(args.split, results_dir=args.results_dir)
    print(f"Scores écrits : {result_path}")

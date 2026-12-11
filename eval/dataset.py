# eval/dataset.py
"""Chargement et validation du manifeste d'evaluation subjects.csv."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

try:
    from eval.config import DATA_DIR, EVAL_DIR
except ImportError:
    from config import DATA_DIR, EVAL_DIR

SPLITS = ("dev", "test")
REQUIRED_COLUMNS = ("subject_id", "split", "face_paths", "finger_paths")
MIN_SAMPLES_PER_MODALITY = 2
DEFAULT_SUBJECTS_CSV = EVAL_DIR / "subjects.csv"


@dataclass(frozen=True)
class EvaluationSubject:
    """Un sujet pseudonymise du manifeste et ses chemins d'images."""

    subject_id: str
    face_paths: tuple[Path, ...]
    finger_paths: tuple[Path, ...]


def _parse_paths(
    raw_paths: str | None,
    *,
    subject_id: str,
    modality: str,
    data_dir: Path | None,
) -> tuple[Path, ...]:
    paths = tuple(
        Path(value.strip()).expanduser()
        for value in (raw_paths or "").split(";")
        if value.strip()
    )
    if len(paths) < MIN_SAMPLES_PER_MODALITY:
        raise ValueError(
            f"Sujet '{subject_id}': {len(paths)} échantillon(s) {modality}; "
            f"au moins {MIN_SAMPLES_PER_MODALITY} requis pour former des paires genuines."
        )
    if data_dir is not None:
        paths = tuple(path if path.is_absolute() else data_dir / path for path in paths)
    return paths


def load_dataset(
    csv_path: Path = DEFAULT_SUBJECTS_CSV,
    data_dir: Path | None = DATA_DIR,
) -> dict[str, list[EvaluationSubject]]:
    """Charge les sujets par split et bloque toute fuite dev/test."""
    csv_path = Path(csv_path)
    root = Path(data_dir).expanduser().resolve() if data_dir is not None else None
    subjects_by_split: dict[str, list[EvaluationSubject]] = {
        split: [] for split in SPLITS
    }
    ids_by_split: dict[str, set[str]] = {split: set() for split in SPLITS}

    with csv_path.open(encoding="utf-8-sig", newline="") as csv_file:
        reader = csv.DictReader(csv_file)
        if reader.fieldnames is None:
            raise ValueError(f"Le manifeste est vide : {csv_path}")
        missing_columns = set(REQUIRED_COLUMNS) - set(reader.fieldnames)
        if missing_columns:
            raise ValueError(
                f"Colonnes manquantes dans {csv_path}: {', '.join(sorted(missing_columns))}."
            )

        for line_number, row in enumerate(reader, start=2):
            subject_id = (row.get("subject_id") or "").strip()
            split = (row.get("split") or "").strip()
            if not subject_id:
                raise ValueError(f"Identifiant sujet vide à la ligne {line_number}.")
            if split not in SPLITS:
                raise ValueError(
                    f"Split invalide à la ligne {line_number}: '{split}'. "
                    f"Valeurs attendues : {', '.join(SPLITS)}."
                )
            if subject_id in ids_by_split[split]:
                raise ValueError(
                    f"Sujet '{subject_id}' déclaré plusieurs fois dans le split '{split}'."
                )
            ids_by_split[split].add(subject_id)
            subjects_by_split[split].append(
                EvaluationSubject(
                    subject_id=subject_id,
                    face_paths=_parse_paths(
                        row.get("face_paths"),
                        subject_id=subject_id,
                        modality="visage(s)",
                        data_dir=root,
                    ),
                    finger_paths=_parse_paths(
                        row.get("finger_paths"),
                        subject_id=subject_id,
                        modality="empreinte(s)",
                        data_dir=root,
                    ),
                )
            )

    if not any(subjects_by_split.values()):
        raise ValueError(f"Aucun sujet dans le manifeste : {csv_path}")

    overlap = ids_by_split["dev"] & ids_by_split["test"]
    if overlap:
        raise AssertionError(
            "Fuite entre les splits dev et test : "
            f"{', '.join(sorted(overlap))} apparaît dans les deux."
        )

    return subjects_by_split

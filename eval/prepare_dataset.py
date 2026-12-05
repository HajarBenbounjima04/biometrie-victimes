# eval/prepare_dataset.py
"""Construit eval/subjects.csv à partir de LFW et FVC Set B (sujets chimériques).

Associe N personnes LFW et N doigts FVC Set B avec une graine fixe (SEED=42),
découpe par sujet en 50 % dev / 50 % test, applique des assertions bloquantes
(aucun chevauchement dev/test, >= 2 échantillons par modalité, fichiers existants)
et écrit eval/subjects.csv sans copier aucune image.
"""

from __future__ import annotations

import argparse
import csv
import random
from collections import defaultdict
from pathlib import Path

try:
    from eval.inspect_datasets import (
        FACE_EXTS,
        FINGER_EXTS,
        FVC_NAME_RE,
        find_fvc_root,
        find_lfw_root,
        resolve_data_dir,
    )
except ImportError:
    from inspect_datasets import (  # type: ignore[no-redef]
        FACE_EXTS,
        FINGER_EXTS,
        FVC_NAME_RE,
        find_fvc_root,
        find_lfw_root,
        resolve_data_dir,
    )

SEED = 42
DEFAULT_SUBJECTS = 60
DEFAULT_MIN_SAMPLES = 4
MIN_ALLOWED_PER_MODALITY = 2


def collect_lfw_subjects(
    lfw_root: Path, data_dir: Path, min_samples: int
) -> list[tuple[str, list[str]]]:
    """Retourne [(nom_personne, [chemins_relatifs_posix])] avec >= min_samples images."""
    eligible: list[tuple[str, list[str]]] = []
    for person_dir in sorted(d for d in lfw_root.iterdir() if d.is_dir()):
        images = sorted(
            f.relative_to(data_dir).as_posix()
            for f in person_dir.iterdir()
            if f.is_file() and f.suffix.lower() in FACE_EXTS
        )
        if len(images) >= min_samples:
            eligible.append((person_dir.name, images))
    return eligible


def collect_fvc_fingers(
    fvc_root: Path, data_dir: Path, min_samples: int
) -> list[tuple[str, list[str]]]:
    """Retourne [(subset:finger_id, [chemins_relatifs_posix])] avec >= min_samples images."""
    grouped: dict[str, list[str]] = defaultdict(list)
    for subset_dir in sorted(d for d in fvc_root.iterdir() if d.is_dir()):
        if "FVC" not in subset_dir.name.upper():
            continue
        for img_path in sorted(subset_dir.rglob("*")):
            if not img_path.is_file() or img_path.suffix.lower() not in FINGER_EXTS:
                continue
            match = FVC_NAME_RE.match(img_path.stem)
            if not match:
                continue
            key = f"{subset_dir.name}:{match.group('finger_id')}"
            grouped[key].append(img_path.relative_to(data_dir).as_posix())

    return [
        (key, sorted(paths))
        for key, paths in sorted(grouped.items())
        if len(paths) >= min_samples
    ]


def validate_rows(rows: list[dict[str, str]], data_dir: Path) -> None:
    """Assertions bloquantes contre les fuites dev/test et les sujets incomplets."""
    if not rows:
        raise ValueError("Aucune ligne générée pour subjects.csv.")

    dev_ids: set[str] = set()
    test_ids: set[str] = set()
    seen_ids: set[str] = set()

    for row in rows:
        sid = row["subject_id"]
        split = row["split"]
        if sid in seen_ids and split not in ("dev", "test"):
            raise ValueError(f"Split invalide pour {sid}: {split}")
        seen_ids.add(sid)

        if split == "dev":
            dev_ids.add(sid)
        elif split == "test":
            test_ids.add(sid)
        else:
            raise ValueError(f"Split inconnu '{split}' pour {sid}.")

        faces = [p for p in row["face_paths"].split(";") if p]
        fingers = [p for p in row["finger_paths"].split(";") if p]

        if len(faces) < MIN_ALLOWED_PER_MODALITY:
            raise ValueError(
                f"Sujet {sid} incomplet (visages={len(faces)} < {MIN_ALLOWED_PER_MODALITY})."
            )
        if len(fingers) < MIN_ALLOWED_PER_MODALITY:
            raise ValueError(
                f"Sujet {sid} incomplet (empreintes={len(fingers)} < {MIN_ALLOWED_PER_MODALITY})."
            )

        for rel_path in faces + fingers:
            if not (data_dir / rel_path).is_file():
                raise FileNotFoundError(f"Fichier introuvable dans DATA_DIR : {rel_path}")

    overlap = dev_ids & test_ids
    if overlap:
        raise AssertionError(f"Chevauchement dev/test détecté : {sorted(overlap)}")


def build_chimeric_rows(
    data_dir: Path,
    n_subjects: int = DEFAULT_SUBJECTS,
    min_samples: int = DEFAULT_MIN_SAMPLES,
    seed: int = SEED,
) -> list[dict[str, str]]:
    """Construit et valide la liste des sujets chimériques dev/test."""
    if min_samples < MIN_ALLOWED_PER_MODALITY:
        raise ValueError(f"min_samples doit être >= {MIN_ALLOWED_PER_MODALITY}.")

    lfw_root = find_lfw_root(data_dir)
    fvc_root = find_fvc_root(data_dir)

    lfw_pool = collect_lfw_subjects(lfw_root, data_dir, min_samples)
    fvc_pool = collect_fvc_fingers(fvc_root, data_dir, min_samples)

    if len(lfw_pool) < n_subjects:
        raise ValueError(
            f"Pas assez de personnes LFW éligibles : {len(lfw_pool)} < {n_subjects}."
        )
    if len(fvc_pool) < n_subjects:
        raise ValueError(
            f"Pas assez de doigts FVC éligibles : {len(fvc_pool)} < {n_subjects}."
        )

    rng = random.Random(seed)
    chosen_faces = rng.sample(lfw_pool, n_subjects)
    chosen_fingers = rng.sample(fvc_pool, n_subjects)
    rng.shuffle(chosen_fingers)

    splits = ["dev"] * (n_subjects // 2) + ["test"] * (n_subjects - n_subjects // 2)
    rng.shuffle(splits)

    rows: list[dict[str, str]] = []
    for idx, ((_, face_paths), (_, finger_paths), split) in enumerate(
        zip(chosen_faces, chosen_fingers, splits), start=1
    ):
        rows.append(
            {
                "subject_id": f"SUBJ_{idx:03d}",
                "split": split,
                "face_paths": ";".join(face_paths[:min_samples]),
                "finger_paths": ";".join(finger_paths[:min_samples]),
            }
        )

    validate_rows(rows, data_dir)
    return rows


def write_subjects_csv(rows: list[dict[str, str]], out_path: Path) -> Path:
    """Écrit le fichier CSV avec les colonnes subject_id,split,face_paths,finger_paths."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(
            f, fieldnames=["subject_id", "split", "face_paths", "finger_paths"]
        )
        writer.writeheader()
        writer.writerows(rows)
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Génère eval/subjects.csv (sujets chimériques).")
    parser.add_argument("--data-dir", type=Path, default=None, help="Chemin vers DATA_DIR.")
    parser.add_argument(
        "--out",
        type=Path,
        default=Path(__file__).resolve().parent / "subjects.csv",
        help="Chemin du CSV de sortie.",
    )
    parser.add_argument("--subjects", type=int, default=DEFAULT_SUBJECTS)
    parser.add_argument("--min-samples", type=int, default=DEFAULT_MIN_SAMPLES)
    args = parser.parse_args()

    data_dir = resolve_data_dir(args.data_dir)
    rows = build_chimeric_rows(
        data_dir=data_dir,
        n_subjects=args.subjects,
        min_samples=args.min_samples,
        seed=SEED,
    )
    out_path = write_subjects_csv(rows, args.out)
    dev_count = sum(1 for r in rows if r["split"] == "dev")
    test_count = sum(1 for r in rows if r["split"] == "test")
    print(f"Écrit : {out_path} ({len(rows)} sujets : {dev_count} dev, {test_count} test)")


if __name__ == "__main__":
    main()

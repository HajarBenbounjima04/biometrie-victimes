"""Dev-only closed- and open-set 1:N identification evaluation."""

from __future__ import annotations

import argparse
import csv
import json
import math
import os
import random
import re
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from backend.app.biometrics.fusion import fuse_scores

try:
    from eval.config import RESULTS_DIR, SEED
except ImportError:
    from config import RESULTS_DIR, SEED

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.decision.thresholds import DEFAULT_THRESHOLDS_PATH, load_thresholds

SCORES_COLUMNS = {
    "subject_a",
    "sample_a",
    "subject_b",
    "sample_b",
    "label",
    "face_score",
    "fp_score",
}
SAMPLE_ID_PATTERN = re.compile(r"^SAMPLE_(\d+)$")
GALLERY_FRACTION = 0.8
DEFAULT_SCORES_PATH = RESULTS_DIR / "scores_dev.csv"
DEFAULT_OUTPUT_PATH = RESULTS_DIR / "identification_dev.json"

SampleRef = tuple[str, int]
PairKey = tuple[SampleRef, SampleRef]


@dataclass(frozen=True)
class IdentificationResult:
    cmc: dict[str, float]
    fnir: float | None
    fpir: float | None
    t_high: float
    thresholds_version: str
    thresholds_provisional: bool
    gallery_subject_count: int
    unknown_subject_count: int
    known_probe_count: int
    unknown_probe_count: int
    score_pair_count: int
    seed: int
    output_path: Path
    available: bool = True
    reason: str | None = None


def _sample_index(value: str, line_number: int) -> int:
    match = SAMPLE_ID_PATTERN.fullmatch(value)
    if match is None:
        raise ValueError(f"Identifiant d'échantillon invalide à la ligne {line_number}.")
    index = int(match.group(1))
    if index < 1 or value != f"SAMPLE_{index:04d}":
        raise ValueError(f"Identifiant d'échantillon invalide à la ligne {line_number}.")
    return index


def _pair_key(sample_a: SampleRef, sample_b: SampleRef) -> PairKey:
    return tuple(sorted((sample_a, sample_b)))


def _read_pair_scores(
    scores_path: Path,
) -> tuple[dict[PairKey, float], dict[str, list[int]]]:
    pair_scores: dict[PairKey, float] = {}
    sample_indices: dict[str, set[int]] = {}

    with scores_path.open(encoding="utf-8-sig", newline="") as scores_file:
        reader = csv.DictReader(scores_file)
        if reader.fieldnames is None:
            raise ValueError(f"Fichier de scores vide : {scores_path}")
        missing_columns = SCORES_COLUMNS - set(reader.fieldnames)
        if missing_columns:
            raise ValueError(
                f"Colonnes manquantes dans {scores_path}: "
                f"{', '.join(sorted(missing_columns))}."
            )

        for line_number, row in enumerate(reader, start=2):
            subject_a = (row.get("subject_a") or "").strip()
            subject_b = (row.get("subject_b") or "").strip()
            if not subject_a or not subject_b:
                raise ValueError(f"Identifiant sujet vide à la ligne {line_number}.")

            sample_a_index = _sample_index(row.get("sample_a") or "", line_number)
            sample_b_index = _sample_index(row.get("sample_b") or "", line_number)
            sample_a = (subject_a, sample_a_index)
            sample_b = (subject_b, sample_b_index)
            if sample_a == sample_b:
                raise ValueError(f"Comparaison d'un échantillon avec lui-même à la ligne {line_number}.")

            label = (row.get("label") or "").strip()
            expected_label = "genuine" if subject_a == subject_b else "impostor"
            if label != expected_label:
                raise ValueError(f"Label incohérent à la ligne {line_number}.")
            try:
                face_score = float(row["face_score"] or "")
                fingerprint_score = float(row["fp_score"] or "")
            except (TypeError, ValueError) as exc:
                raise ValueError(
                    f"Score non numérique à la ligne {line_number}."
                ) from exc
            if (
                not math.isfinite(face_score)
                or not -1.0 <= face_score <= 1.0
                or not math.isfinite(fingerprint_score)
                or not 0.0 <= fingerprint_score <= 1.0
            ):
                raise ValueError(f"Score hors limites à la ligne {line_number}.")

            key = _pair_key(sample_a, sample_b)
            if key in pair_scores:
                raise ValueError(f"Paire dupliquée à la ligne {line_number}.")
            pair_scores[key] = fuse_scores(face_score, fingerprint_score).score
            sample_indices.setdefault(subject_a, set()).add(sample_a_index)
            sample_indices.setdefault(subject_b, set()).add(sample_b_index)

    return pair_scores, {
        subject_id: sorted(indices)
        for subject_id, indices in sample_indices.items()
    }


def _identification_unavailability(
    sample_indices: dict[str, list[int]],
) -> str | None:
    """Explique pourquoi une évaluation 1:N n'est pas calculable, sans exposer d'identité."""
    if len(sample_indices) < 2:
        return (
            "Effectif insuffisant pour l'identification ouverte : au moins deux "
            "sujets sont requis."
        )
    if any(len(indices) < 2 for indices in sample_indices.values()):
        return (
            "Effectif insuffisant pour l'identification ouverte : chaque sujet "
            "doit disposer d'au moins deux échantillons valides et contigus."
        )
    return None


def _unavailable_identification_report(
    *,
    split: str,
    seed: int,
    thresholds: Any,
    pair_scores: dict[PairKey, float],
    sample_indices: dict[str, list[int]],
    reason: str,
) -> dict[str, object]:
    return {
        "split": split,
        "seed": seed,
        "frozen": split == "test",
        "available": False,
        "reason": reason,
        "sample_count": sum(len(indices) for indices in sample_indices.values()),
        "subject_count": len(sample_indices),
        "score_pair_count": len(pair_scores),
        "t_high": thresholds.t_high,
        "thresholds_version": thresholds.version,
        "thresholds_provisional": thresholds.provisional,
    }


def _rank_probe(
    probe: SampleRef,
    gallery: dict[str, SampleRef],
    pair_scores: dict[PairKey, float],
) -> list[tuple[str, float]]:
    scores = [
        (subject_id, pair_scores[_pair_key(probe, gallery_sample)])
        for subject_id, gallery_sample in gallery.items()
    ]
    return sorted(scores, key=lambda result: (-result[1], result[0]))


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


def evaluate_identification(
    split: str,
    *,
    scores_path: Path = DEFAULT_SCORES_PATH,
    thresholds_path: Path = DEFAULT_THRESHOLDS_PATH,
    output_path: Path = DEFAULT_OUTPUT_PATH,
    seed: int = SEED,
    frozen: bool = False,
) -> IdentificationResult:
    """Evaluate CMC and open-set FNIR/FPIR; TEST is allowed only in frozen mode."""
    if split == "dev":
        if frozen:
            raise ValueError("Le mode --frozen est réservé au split test.")
    elif split == "test":
        if not frozen:
            raise ValueError(
                "Identification evaluation is restricted to the dev split "
                "(the test split requires --frozen)."
            )
        try:
            from eval.freeze_guard import validate_frozen_configs
        except ImportError:  # pragma: no cover
            from freeze_guard import validate_frozen_configs
        validate_frozen_configs(thresholds_path=thresholds_path)
    else:
        raise ValueError(f"Split invalide : {split}.")
    if type(seed) is not int or seed < 0:
        raise ValueError("seed doit être un entier positif ou nul.")

    scores_path = Path(scores_path)
    expected_name = f"scores_{split}.csv"
    if scores_path.name != expected_name:
        raise ValueError(f"L'évaluation exige le fichier canonique {expected_name}.")
    thresholds = load_thresholds(thresholds_path)
    pair_scores, sample_indices = _read_pair_scores(scores_path)
    output_path = Path(output_path)
    unavailability_reason = _identification_unavailability(sample_indices)
    if unavailability_reason is not None:
        if split == "test":
            report = _unavailable_identification_report(
                split=split,
                seed=seed,
                thresholds=thresholds,
                pair_scores=pair_scores,
                sample_indices=sample_indices,
                reason=unavailability_reason,
            )
            _atomic_write(
                output_path,
                json.dumps(report, ensure_ascii=False, indent=2) + "\n",
            )
            return IdentificationResult(
                cmc={},
                fnir=None,
                fpir=None,
                t_high=thresholds.t_high,
                thresholds_version=thresholds.version,
                thresholds_provisional=thresholds.provisional,
                gallery_subject_count=0,
                unknown_subject_count=len(sample_indices),
                known_probe_count=0,
                unknown_probe_count=0,
                score_pair_count=len(pair_scores),
                seed=seed,
                output_path=output_path,
                available=False,
                reason=unavailability_reason,
            )
        raise ValueError(unavailability_reason)

    subject_ids = sorted(sample_indices)
    random.Random(seed).shuffle(subject_ids)
    gallery_count = min(
        len(subject_ids) - 1,
        max(1, math.floor(len(subject_ids) * GALLERY_FRACTION)),
    )
    gallery_subjects = set(subject_ids[:gallery_count])
    unknown_subjects = set(subject_ids[gallery_count:])
    gallery = {
        subject_id: (subject_id, sample_indices[subject_id][0])
        for subject_id in sorted(gallery_subjects)
    }

    known_probes = [
        (subject_id, index)
        for subject_id in sorted(gallery_subjects)
        for index in sample_indices[subject_id][1:]
    ]
    unknown_probes = [
        (subject_id, index)
        for subject_id in sorted(unknown_subjects)
        for index in sample_indices[subject_id]
    ]

    required_pairs = {
        _pair_key(probe, gallery_sample)
        for probe in known_probes + unknown_probes
        for gallery_sample in gallery.values()
    }
    missing_pairs = required_pairs - pair_scores.keys()
    if missing_pairs:
        raise ValueError(
            f"Couverture incomplète du CSV : {len(missing_pairs)} paire(s) "
            "galerie-sonde manquante(s); augmentez MAX_IMPOSTOR_PAIRS et "
            "recalculez scores_dev.csv."
        )

    known_ranks: list[int] = []
    accepted_known = 0
    for probe in known_probes:
        ranked = _rank_probe(probe, gallery, pair_scores)
        true_rank = next(
            rank
            for rank, (subject_id, _) in enumerate(ranked, start=1)
            if subject_id == probe[0]
        )
        known_ranks.append(true_rank)
        if ranked[0][0] == probe[0] and ranked[0][1] >= thresholds.t_high:
            accepted_known += 1

    accepted_unknown = sum(
        _rank_probe(probe, gallery, pair_scores)[0][1] >= thresholds.t_high
        for probe in unknown_probes
    )
    cmc = {
        f"rank_{rank}": sum(true_rank <= rank for true_rank in known_ranks)
        / len(known_ranks)
        for rank in range(1, 6)
    }
    fnir = 1.0 - accepted_known / len(known_probes)
    fpir = accepted_unknown / len(unknown_probes)

    result_data = {
        "split": split,
        "seed": seed,
        "frozen": split == "test",
        "available": True,
        "gallery_fraction": GALLERY_FRACTION,
        "gallery_subject_count": len(gallery_subjects),
        "unknown_subject_count": len(unknown_subjects),
        "known_probe_count": len(known_probes),
        "unknown_probe_count": len(unknown_probes),
        "score_pair_count": len(pair_scores),
        "cmc": cmc,
        "fnir": fnir,
        "fpir": fpir,
        "t_high": thresholds.t_high,
        "thresholds_version": thresholds.version,
        "thresholds_provisional": thresholds.provisional,
    }
    _atomic_write(
        output_path,
        json.dumps(result_data, ensure_ascii=False, indent=2) + "\n",
    )

    return IdentificationResult(
        cmc=cmc,
        fnir=fnir,
        fpir=fpir,
        t_high=thresholds.t_high,
        thresholds_version=thresholds.version,
        thresholds_provisional=thresholds.provisional,
        gallery_subject_count=len(gallery_subjects),
        unknown_subject_count=len(unknown_subjects),
        known_probe_count=len(known_probes),
        unknown_probe_count=len(unknown_probes),
        score_pair_count=len(pair_scores),
        seed=seed,
        output_path=output_path,
        available=True,
        reason=None,
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Évalue l'identification 1:N sur le split de développement."
    )
    parser.add_argument("--split", default="dev")
    parser.add_argument("--scores", type=Path, default=DEFAULT_SCORES_PATH)
    parser.add_argument("--thresholds", type=Path, default=DEFAULT_THRESHOLDS_PATH)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT_PATH)
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument(
        "--frozen",
        action="store_true",
        help="Autorise le split test uniquement avec les configurations figées.",
    )
    args = parser.parse_args()

    result = evaluate_identification(
        args.split,
        scores_path=args.scores,
        thresholds_path=args.thresholds,
        output_path=args.output,
        seed=args.seed,
        frozen=args.frozen,
    )
    if not result.available:
        print(
            "Identification indisponible pour ce split : "
            f"{result.reason} Rapport : {result.output_path}"
        )
        return
    print(
        f"Identification {args.split} : CMC@1={result.cmc['rank_1']:.4f}, "
        f"FNIR={result.fnir:.4f}, FPIR={result.fpir:.4f}"
    )


if __name__ == "__main__":
    main()

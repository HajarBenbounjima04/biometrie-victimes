"""Évaluation de vérification sur les scores TEST avec paramètres figés."""

from __future__ import annotations

import argparse
import csv
import json
import math
import os
import re
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.biometrics.fusion import fuse_scores

try:
    from eval.config import SEED
    from eval.freeze_guard import (
        CALIBRATION_METADATA_PATH,
        FROZEN_FUSION_SHA256,
        FROZEN_THRESHOLDS_SHA256,
        TEST_RESULTS_DIR,
        validate_frozen_configs,
    )
    from eval.metrics import eer, far_frr, frr_at_far, roc_auc
except ImportError:  # pragma: no cover - exécution depuis eval/
    from config import SEED
    from freeze_guard import (
        CALIBRATION_METADATA_PATH,
        FROZEN_FUSION_SHA256,
        FROZEN_THRESHOLDS_SHA256,
        TEST_RESULTS_DIR,
        validate_frozen_configs,
    )
    from metrics import eer, far_frr, frr_at_far, roc_auc

SCORES_COLUMNS = {
    "subject_a",
    "sample_a",
    "subject_b",
    "sample_b",
    "label",
    "face_score",
    "fp_score",
}
SAMPLE_PATTERN = re.compile(r"^SAMPLE_(\d+)$")
MODALITY_LABELS = ("face", "fingerprint", "fusion")
DEFAULT_SCORES_PATH = TEST_RESULTS_DIR / "scores_test.csv"
DEFAULT_OUTPUT_PATH = TEST_RESULTS_DIR / "metrics_test.json"


@dataclass(frozen=True)
class TestPair:
    subject_a: str
    sample_a: str
    subject_b: str
    sample_b: str
    label: str
    face_score: float
    fp_score: float
    fusion_score: float

    @property
    def sample_key_a(self) -> tuple[str, str]:
        return (self.subject_a, self.sample_a)

    @property
    def sample_key_b(self) -> tuple[str, str]:
        return (self.subject_b, self.sample_b)


@dataclass(frozen=True)
class TestScores:
    pairs: tuple[TestPair, ...]
    sample_count: int
    genuine_pairs: int
    impostor_pairs: int

    def by_modality(self) -> dict[str, tuple[list[float], list[float]]]:
        genuine: dict[str, list[float]] = {name: [] for name in MODALITY_LABELS}
        impostor: dict[str, list[float]] = {name: [] for name in MODALITY_LABELS}
        for pair in self.pairs:
            target = genuine if pair.label == "genuine" else impostor
            target["face"].append(pair.face_score)
            target["fingerprint"].append(pair.fp_score)
            target["fusion"].append(pair.fusion_score)
        return {name: (genuine[name], impostor[name]) for name in MODALITY_LABELS}


def _sample_index(value: str, line_number: int) -> int:
    match = SAMPLE_PATTERN.fullmatch(value)
    if match is None:
        raise ValueError(f"Identifiant d'échantillon invalide à la ligne {line_number}.")
    index = int(match.group(1))
    if index < 1 or value != f"SAMPLE_{index:04d}":
        raise ValueError(f"Identifiant d'échantillon invalide à la ligne {line_number}.")
    return index


def load_test_scores(
    scores_path: Path = DEFAULT_SCORES_PATH,
    *,
    validate_freeze: bool = True,
) -> TestScores:
    scores_path = Path(scores_path)
    if scores_path.name != "scores_test.csv":
        raise ValueError("L'évaluation TEST exige le fichier canonique scores_test.csv.")
    if validate_freeze:
        validate_frozen_configs()

    pairs: list[TestPair] = []
    seen_pairs: set[tuple[tuple[str, str], tuple[str, str]]] = set()
    samples: set[tuple[str, str]] = set()
    with scores_path.open(encoding="utf-8-sig", newline="") as scores_file:
        reader = csv.DictReader(scores_file)
        if reader.fieldnames is None:
            raise ValueError(f"Fichier de scores vide : {scores_path}")
        missing = SCORES_COLUMNS - set(reader.fieldnames)
        if missing:
            raise ValueError(
                f"Colonnes manquantes dans {scores_path}: "
                f"{', '.join(sorted(missing))}."
            )
        for line_number, row in enumerate(reader, start=2):
            subject_a = (row.get("subject_a") or "").strip()
            subject_b = (row.get("subject_b") or "").strip()
            sample_a = (row.get("sample_a") or "").strip()
            sample_b = (row.get("sample_b") or "").strip()
            if not subject_a or not subject_b:
                raise ValueError(f"Identifiant sujet vide à la ligne {line_number}.")
            _sample_index(sample_a, line_number)
            _sample_index(sample_b, line_number)
            if (subject_a, sample_a) == (subject_b, sample_b):
                raise ValueError(
                    f"Comparaison d'un échantillon avec lui-même à la ligne {line_number}."
                )
            label = (row.get("label") or "").strip()
            expected_label = "genuine" if subject_a == subject_b else "impostor"
            if label != expected_label:
                raise ValueError(f"Label incohérent à la ligne {line_number}.")
            try:
                face_score = float(row["face_score"] or "")
                fp_score = float(row["fp_score"] or "")
            except (TypeError, ValueError) as exc:
                raise ValueError(
                    f"Score non numérique à la ligne {line_number}."
                ) from exc
            if (
                not math.isfinite(face_score)
                or not -1.0 <= face_score <= 1.0
                or not math.isfinite(fp_score)
                or not 0.0 <= fp_score <= 1.0
            ):
                raise ValueError(f"Score hors limites à la ligne {line_number}.")

            pair_key = tuple(
                sorted(((subject_a, sample_a), (subject_b, sample_b)))
            )
            if pair_key in seen_pairs:
                raise ValueError(f"Paire dupliquée à la ligne {line_number}.")
            seen_pairs.add(pair_key)
            samples.add((subject_a, sample_a))
            samples.add((subject_b, sample_b))
            pairs.append(
                TestPair(
                    subject_a=subject_a,
                    sample_a=sample_a,
                    subject_b=subject_b,
                    sample_b=sample_b,
                    label=label,
                    face_score=face_score,
                    fp_score=fp_score,
                    fusion_score=fuse_scores(face_score, fp_score).score,
                )
            )

    genuine_pairs = sum(pair.label == "genuine" for pair in pairs)
    impostor_pairs = sum(pair.label == "impostor" for pair in pairs)
    if not genuine_pairs or not impostor_pairs:
        raise ValueError("Le jeu test doit contenir des paires genuines et imposteurs.")
    return TestScores(
        pairs=tuple(pairs),
        sample_count=len(samples),
        genuine_pairs=genuine_pairs,
        impostor_pairs=impostor_pairs,
    )


def verification_metrics(
    genuine: list[float],
    impostor: list[float],
    *,
    t_high: float,
    far_target: float,
) -> dict[str, float]:
    far_values, frr_values = far_frr(genuine, impostor, [t_high])
    return {
        "eer": eer(genuine, impostor),
        "auc": roc_auc(genuine, impostor),
        "far_at_t_high": float(far_values[0]),
        "frr_at_t_high": float(frr_values[0]),
        "frr_at_far_target": frr_at_far(genuine, impostor, far_target),
    }


def evaluate_test_metrics(
    scores_path: Path = DEFAULT_SCORES_PATH,
    *,
    output_path: Path = DEFAULT_OUTPUT_PATH,
    calibration_metadata_path: Path = CALIBRATION_METADATA_PATH,
    far_target: float | None = None,
    validate_freeze: bool = True,
) -> dict[str, Any]:
    """Calcule les métriques agrégées TEST sans jamais recalibrer les paramètres."""
    if validate_freeze:
        _, thresholds = validate_frozen_configs()
    else:
        from app.decision.thresholds import load_thresholds

        thresholds = load_thresholds()
    if far_target is None:
        metadata = json.loads(Path(calibration_metadata_path).read_text(encoding="utf-8"))
        if metadata.get("thresholds_version") != thresholds.version:
            raise ValueError("Métadonnées de calibration incompatibles avec le gel.")
        if not math.isclose(
            float(metadata["t_high"]), thresholds.t_high, rel_tol=0.0, abs_tol=1e-15
        ):
            raise ValueError("Seuil t_high des métadonnées différent du seuil figé.")
        far_target = float(metadata["far_target_effective"])
    if not math.isfinite(far_target) or not 0.0 <= far_target <= 1.0:
        raise ValueError("La cible FAR doit être un nombre fini dans [0, 1].")

    scores = load_test_scores(scores_path, validate_freeze=validate_freeze)
    modalities = {
        name: verification_metrics(
            genuine,
            impostor,
            t_high=thresholds.t_high,
            far_target=far_target,
        )
        for name, (genuine, impostor) in scores.by_modality().items()
    }
    result: dict[str, Any] = {
        "split": "test",
        "seed": SEED,
        "frozen": True,
        "thresholds_version": thresholds.version,
        "thresholds_provisional": thresholds.provisional,
        "t_high": thresholds.t_high,
        "far_target_effective": far_target,
        "sample_count": scores.sample_count,
        "genuine_pairs": scores.genuine_pairs,
        "impostor_pairs": scores.impostor_pairs,
        "modalities": modalities,
        "fusion_config_sha256": FROZEN_FUSION_SHA256,
        "thresholds_config_sha256": FROZEN_THRESHOLDS_SHA256,
        "limitations": (
            "Mesures TEST uniques avec paramètres gelés; faible effectif et "
            "intervalles de confiance par sujet fournis séparément par la "
            "comparaison des modalités."
        ),
    }
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="",
            prefix=f".{output_path.name}-",
            suffix=".tmp",
            dir=output_path.parent,
            delete=False,
        ) as temporary_file:
            temporary_path = Path(temporary_file.name)
            temporary_file.write(
                json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
            )
        os.replace(temporary_path, output_path)
        temporary_path = None
    finally:
        if temporary_path is not None and temporary_path.exists():
            temporary_path.unlink()
    return result


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Calcule les métriques de vérification TEST avec les paramètres figés."
    )
    parser.add_argument("--split", choices=("test",), default="test")
    parser.add_argument("--scores", type=Path, default=DEFAULT_SCORES_PATH)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT_PATH)
    parser.add_argument(
        "--calibration-metadata", type=Path, default=CALIBRATION_METADATA_PATH
    )
    args = parser.parse_args()
    result = evaluate_test_metrics(
        args.scores,
        output_path=args.output,
        calibration_metadata_path=args.calibration_metadata,
    )
    print(
        f"Métriques TEST écrites : {args.output} "
        f"({result['genuine_pairs']} genuines, {result['impostor_pairs']} imposteurs)"
    )


if __name__ == "__main__":
    main()

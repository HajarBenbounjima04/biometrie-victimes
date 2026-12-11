# eval/tune_fusion.py
"""Réglage dev-only des poids de fusion par minimisation de l'EER."""

from __future__ import annotations

import argparse
import csv
import json
import math
import os
import tempfile
from dataclasses import dataclass
from datetime import UTC, datetime
from io import StringIO
from pathlib import Path
from typing import Any

from backend.app.biometrics.fusion.config import FusionConfig
from backend.app.biometrics.fusion.normalize import MinMaxNormalizer

try:
    from eval.config import EVAL_DIR, RESULTS_DIR, SEED
    from eval.metrics import eer
except ImportError:
    from config import EVAL_DIR, RESULTS_DIR, SEED
    from metrics import eer

SCORES_COLUMNS = {"label", "face_score", "fp_score"}
SWEEP_COLUMNS = ("face_weight", "fingerprint_weight", "eer")
DEFAULT_SCORES_PATH = RESULTS_DIR / "scores_dev.csv"
DEFAULT_SWEEP_PATH = RESULTS_DIR / "fusion_sweep.csv"
DEFAULT_FUSION_CONFIG = EVAL_DIR.parent / "backend" / "config" / "fusion.json"
WEIGHT_STEPS = 20


@dataclass(frozen=True)
class TuningResult:
    face_weight: float
    fingerprint_weight: float
    eer: float
    dev_size: int
    sweep_path: Path
    config_path: Path


def _read_dev_scores(
    scores_path: Path,
) -> tuple[
    tuple[list[float], list[float], list[float], list[float]],
    tuple[list[float], list[float]],
]:
    face_scores: list[float] = []
    fingerprint_scores: list[float] = []
    genuine_face: list[float] = []
    genuine_fingerprint: list[float] = []
    impostor_face: list[float] = []
    impostor_fingerprint: list[float] = []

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
            label = (row.get("label") or "").strip()
            if label not in {"genuine", "impostor"}:
                raise ValueError(f"Label invalide à la ligne {line_number}: '{label}'.")
            try:
                face_score = float(row["face_score"] or "")
                fingerprint_score = float(row["fp_score"] or "")
            except (TypeError, ValueError) as exc:
                raise ValueError(f"Score non numérique à la ligne {line_number}.") from exc
            if (
                not math.isfinite(face_score)
                or not -1.0 <= face_score <= 1.0
                or not math.isfinite(fingerprint_score)
                or not 0.0 <= fingerprint_score <= 1.0
            ):
                raise ValueError(f"Score hors limites à la ligne {line_number}.")

            face_scores.append(face_score)
            fingerprint_scores.append(fingerprint_score)
            if label == "genuine":
                genuine_face.append(face_score)
                genuine_fingerprint.append(fingerprint_score)
            else:
                impostor_face.append(face_score)
                impostor_fingerprint.append(fingerprint_score)

    if not face_scores:
        raise ValueError(f"Aucun score dev dans {scores_path}.")
    if not genuine_face or not impostor_face:
        raise ValueError("Le jeu dev doit contenir des paires genuines et imposteurs.")
    return (
        (face_scores, fingerprint_scores, genuine_face, genuine_fingerprint),
        (impostor_face, impostor_fingerprint),
    )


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


def tune_fusion(
    split: str,
    *,
    scores_path: Path = DEFAULT_SCORES_PATH,
    sweep_path: Path = DEFAULT_SWEEP_PATH,
    config_path: Path = DEFAULT_FUSION_CONFIG,
    seed: int = SEED,
) -> TuningResult:
    """Ajuste les normalizers et poids dev-only; les égalités favorisent l'équilibre."""
    if split != "dev":
        raise ValueError("Fusion weight tuning is restricted to the dev split.")
    if type(seed) is not int or seed < 0:
        raise ValueError("seed doit être un entier positif ou nul.")

    scores_path = Path(scores_path)
    if scores_path.name != "scores_dev.csv":
        raise ValueError("Le réglage exige le fichier canonique scores_dev.csv.")
    (
        face_scores,
        fingerprint_scores,
        genuine_face,
        genuine_fingerprint,
    ), (impostor_face, impostor_fingerprint) = _read_dev_scores(scores_path)

    face_normalizer = MinMaxNormalizer().fit(face_scores)
    fingerprint_normalizer = MinMaxNormalizer().fit(fingerprint_scores)
    genuine_face_norm = [face_normalizer.transform(score) for score in genuine_face]
    genuine_fingerprint_norm = [
        fingerprint_normalizer.transform(score) for score in genuine_fingerprint
    ]
    impostor_face_norm = [
        face_normalizer.transform(score) for score in impostor_face
    ]
    impostor_fingerprint_norm = [
        fingerprint_normalizer.transform(score) for score in impostor_fingerprint
    ]

    sweep: list[dict[str, float]] = []
    for step in range(WEIGHT_STEPS + 1):
        face_weight = step / WEIGHT_STEPS
        fingerprint_weight = 1.0 - face_weight
        fused_genuine = [
            face_weight * face_score + fingerprint_weight * fingerprint_score
            for face_score, fingerprint_score in zip(
                genuine_face_norm, genuine_fingerprint_norm, strict=True
            )
        ]
        fused_impostor = [
            face_weight * face_score + fingerprint_weight * fingerprint_score
            for face_score, fingerprint_score in zip(
                impostor_face_norm, impostor_fingerprint_norm, strict=True
            )
        ]
        sweep.append(
            {
                "face_weight": face_weight,
                "fingerprint_weight": fingerprint_weight,
                "eer": eer(fused_genuine, fused_impostor),
            }
        )

    best = min(
        sweep,
        key=lambda result: (
            result["eer"],
            abs(result["face_weight"] - 0.5),
        ),
    )
    sweep_path = Path(sweep_path)
    sweep_content = _sweep_csv(sweep)
    _atomic_write(sweep_path, sweep_content)

    tuning_date = datetime.now(UTC).date()
    config_data: dict[str, Any] = {
        "weights": {
            "face": best["face_weight"],
            "fingerprint": best["fingerprint_weight"],
        },
        "face_min": face_normalizer.to_dict()["min"],
        "face_max": face_normalizer.to_dict()["max"],
        "fp_min": fingerprint_normalizer.to_dict()["min"],
        "fp_max": fingerprint_normalizer.to_dict()["max"],
        "version": f"dev-tuned-{tuning_date.isoformat()}",
        "provisional": False,
        "tuning": {
            "date": tuning_date.isoformat(),
            "seed": seed,
            "dev_size": len(face_scores),
        },
    }
    validated_config = FusionConfig.model_validate(config_data)
    config_content = json.dumps(
        validated_config.model_dump(mode="json"),
        ensure_ascii=False,
        indent=2,
    ) + "\n"
    config_path = Path(config_path)
    _atomic_write(config_path, config_content)

    return TuningResult(
        face_weight=best["face_weight"],
        fingerprint_weight=best["fingerprint_weight"],
        eer=best["eer"],
        dev_size=len(face_scores),
        sweep_path=sweep_path,
        config_path=config_path,
    )


def _sweep_csv(sweep: list[dict[str, float]]) -> str:
    buffer = StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=SWEEP_COLUMNS)
    writer.writeheader()
    writer.writerows(sweep)
    return buffer.getvalue()


def main() -> None:
    parser = argparse.ArgumentParser(description="Règle la fusion sur le split de développement.")
    parser.add_argument("--split", required=True)
    parser.add_argument("--scores", type=Path, default=DEFAULT_SCORES_PATH)
    parser.add_argument("--sweep-out", type=Path, default=DEFAULT_SWEEP_PATH)
    parser.add_argument("--config-out", type=Path, default=DEFAULT_FUSION_CONFIG)
    args = parser.parse_args()
    result = tune_fusion(
        args.split,
        scores_path=args.scores,
        sweep_path=args.sweep_out,
        config_path=args.config_out,
    )
    print(
        f"Fusion réglée : face={result.face_weight:.2f}, "
        f"empreinte={result.fingerprint_weight:.2f}, EER={result.eer:.6f}"
    )


if __name__ == "__main__":
    main()

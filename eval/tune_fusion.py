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
PAIR_ID_COLUMNS = ("subject_a", "sample_a", "subject_b", "sample_b")
SWEEP_COLUMNS = (
    "w_face",
    "w_fingerprint",
    "eer",
    "genuine_pairs",
    "impostor_pairs",
    "total_pairs",
)
DEFAULT_SCORES_PATH = RESULTS_DIR / "scores_dev.csv"
DEFAULT_SWEEP_PATH = RESULTS_DIR / "fusion_sweep.csv"
DEFAULT_FUSION_CONFIG = EVAL_DIR.parent / "backend" / "config" / "fusion.json"
WEIGHT_STEPS = 20


@dataclass(frozen=True)
class _DevScores:
    face_scores: list[float]
    fingerprint_scores: list[float]
    genuine_face: list[float]
    genuine_fingerprint: list[float]
    impostor_face: list[float]
    impostor_fingerprint: list[float]
    dev_samples: int


@dataclass(frozen=True)
class TuningResult:
    face_weight: float
    fingerprint_weight: float
    eer: float
    dev_size: int
    dev_samples: int
    genuine_pairs: int
    impostor_pairs: int
    sweep_path: Path
    config_path: Path


def _read_dev_scores(scores_path: Path) -> _DevScores:
    face_scores: list[float] = []
    fingerprint_scores: list[float] = []
    genuine_face: list[float] = []
    genuine_fingerprint: list[float] = []
    impostor_face: list[float] = []
    impostor_fingerprint: list[float] = []
    observed_samples: set[tuple[str, str]] = set()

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

        present_id_columns = [c for c in PAIR_ID_COLUMNS if c in reader.fieldnames]
        if present_id_columns and len(present_id_columns) != len(PAIR_ID_COLUMNS):
            missing_ids = [c for c in PAIR_ID_COLUMNS if c not in reader.fieldnames]
            raise ValueError(
                f"Colonnes d'identification incomplètes dans {scores_path}: "
                f"{', '.join(missing_ids)}."
            )
        track_samples = len(present_id_columns) == len(PAIR_ID_COLUMNS)

        for line_number, row in enumerate(reader, start=2):
            label = (row.get("label") or "").strip()
            if label not in {"genuine", "impostor"}:
                raise ValueError(f"Label invalide à la ligne {line_number}: '{label}'.")

            if track_samples:
                ids = tuple((row.get(column) or "").strip() for column in PAIR_ID_COLUMNS)
                if any(not value for value in ids):
                    raise ValueError(
                        f"Identifiants d'échantillon manquants à la ligne {line_number}."
                    )
                observed_samples.add((ids[0], ids[1]))
                observed_samples.add((ids[2], ids[3]))

            try:
                face_score = float(row.get("face_score") or "")
                fingerprint_score = float(row.get("fp_score") or "")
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
    dev_samples = len(observed_samples) if track_samples else len(face_scores)
    return _DevScores(
        face_scores=face_scores,
        fingerprint_scores=fingerprint_scores,
        genuine_face=genuine_face,
        genuine_fingerprint=genuine_fingerprint,
        impostor_face=impostor_face,
        impostor_fingerprint=impostor_fingerprint,
        dev_samples=dev_samples,
    )


def _atomic_write_bytes(path: Path, payload: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            prefix=f".{path.name}-",
            suffix=".tmp",
            dir=path.parent,
            delete=False,
        ) as temporary_file:
            temporary_path = Path(temporary_file.name)
            temporary_file.write(payload)
        os.replace(temporary_path, path)
        temporary_path = None
    finally:
        if temporary_path is not None and temporary_path.exists():
            temporary_path.unlink()


def _write_outputs(outputs: list[tuple[Path, str]]) -> None:
    """Écrit les sorties en restaurant les contenus précédents en cas d'échec."""
    prepared = [(path, content.encode("utf-8")) for path, content in outputs]
    previous = [
        (path, path.read_bytes() if path.is_file() else None)
        for path, _ in prepared
    ]
    try:
        for path, payload in prepared:
            _atomic_write_bytes(path, payload)
    except Exception:
        for path, payload in previous:
            try:
                if payload is None:
                    path.unlink(missing_ok=True)
                else:
                    _atomic_write_bytes(path, payload)
            except OSError:
                pass
        raise


def tune_fusion(
    split: str,
    *,
    scores_path: Path = DEFAULT_SCORES_PATH,
    sweep_path: Path = DEFAULT_SWEEP_PATH,
    config_path: Path = DEFAULT_FUSION_CONFIG,
    seed: int = SEED,
) -> TuningResult:
    """Règle les normalizers et poids sur DEV uniquement.

    Le balayage minimise l'EER ; à EER égal, le poids le plus proche de 0,5
    est retenu, puis le plus petit poids visage en cas d'égalité parfaite.
    Les fichiers existants sont restaurés si l'écriture d'une sortie échoue.
    """
    if split != "dev":
        raise ValueError("Fusion weight tuning is restricted to the dev split.")
    if type(seed) is not int or seed < 0:
        raise ValueError("seed doit être un entier positif ou nul.")

    scores_path = Path(scores_path)
    if scores_path.name != "scores_dev.csv":
        raise ValueError("Le réglage exige le fichier canonique scores_dev.csv.")
    scores = _read_dev_scores(scores_path)

    face_normalizer = MinMaxNormalizer().fit(scores.face_scores)
    fingerprint_normalizer = MinMaxNormalizer().fit(scores.fingerprint_scores)
    genuine_face_norm = [
        face_normalizer.transform(score) for score in scores.genuine_face
    ]
    genuine_fingerprint_norm = [
        fingerprint_normalizer.transform(score)
        for score in scores.genuine_fingerprint
    ]
    impostor_face_norm = [
        face_normalizer.transform(score) for score in scores.impostor_face
    ]
    impostor_fingerprint_norm = [
        fingerprint_normalizer.transform(score)
        for score in scores.impostor_fingerprint
    ]

    genuine_pairs = len(scores.genuine_face)
    impostor_pairs = len(scores.impostor_face)
    total_pairs = genuine_pairs + impostor_pairs
    sweep: list[dict[str, float | int]] = []
    for step in range(WEIGHT_STEPS + 1):
        face_weight = step / WEIGHT_STEPS
        fingerprint_weight = (WEIGHT_STEPS - step) / WEIGHT_STEPS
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
                "w_face": face_weight,
                "w_fingerprint": fingerprint_weight,
                "eer": float(eer(fused_genuine, fused_impostor)),
                "genuine_pairs": genuine_pairs,
                "impostor_pairs": impostor_pairs,
                "total_pairs": total_pairs,
            }
        )

    best = min(
        sweep,
        key=lambda result: (
            result["eer"],
            abs(float(result["w_face"]) - 0.5),
            float(result["w_face"]),
        ),
    )
    sweep_content = _sweep_csv(sweep)

    tuning_date = datetime.now(UTC).date()
    limitations = (
        "Limites : faible effectif "
        f"({scores.dev_samples} échantillons DEV, {total_pairs} paires : "
        f"{genuine_pairs} genuines, {impostor_pairs} imposteurs). "
        "Résultat exploratoire, poids non statistiquement robustes, "
        "non validés pour la production et non gelés (gel prévu en T21.1)."
    )
    config_data: dict[str, Any] = {
        "weights": {
            "face": best["w_face"],
            "fingerprint": best["w_fingerprint"],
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
            "dev_size": total_pairs,
            "dev_samples": scores.dev_samples,
            "genuine_pairs": genuine_pairs,
            "impostor_pairs": impostor_pairs,
            "total_pairs": total_pairs,
            "split": "dev",
            "dev_only": True,
            "low_sample_size": True,
            "production_ready": False,
            "limitations": limitations,
        },
    }
    validated_config = FusionConfig.model_validate(config_data)
    config_content = (
        json.dumps(
            validated_config.model_dump(mode="json"),
            ensure_ascii=False,
            indent=2,
        )
        + "\n"
    )

    sweep_path = Path(sweep_path)
    config_path = Path(config_path)
    _write_outputs([(sweep_path, sweep_content), (config_path, config_content)])

    return TuningResult(
        face_weight=float(best["w_face"]),
        fingerprint_weight=float(best["w_fingerprint"]),
        eer=float(best["eer"]),
        dev_size=total_pairs,
        dev_samples=scores.dev_samples,
        genuine_pairs=genuine_pairs,
        impostor_pairs=impostor_pairs,
        sweep_path=sweep_path,
        config_path=config_path,
    )


def _sweep_csv(sweep: list[dict[str, float | int]]) -> str:
    buffer = StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=SWEEP_COLUMNS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(sweep)
    return buffer.getvalue()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Règle la fusion sur le split de développement."
    )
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
        f"Fusion réglée sur DEV : {result.dev_samples} échantillons, "
        f"{result.dev_size} paires ({result.genuine_pairs} genuines, "
        f"{result.impostor_pairs} imposteurs) ; "
        f"visage={result.face_weight:.2f}, empreinte={result.fingerprint_weight:.2f}, "
        f"EER={result.eer:.6f}"
    )


if __name__ == "__main__":
    main()

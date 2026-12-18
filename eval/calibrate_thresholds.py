"""Dev-only calibration of three-zone decision thresholds."""

from __future__ import annotations

import argparse
import csv
import json
import math
import os
import sys
import tempfile
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.biometrics.fusion import fuse_scores, load_fusion_config
from app.decision.thresholds import (
    DEFAULT_THRESHOLDS_PATH,
    Thresholds,
    load_thresholds,
)

try:
    from eval.config import FAR_TARGET, FRR_TARGET, RESULTS_DIR, SEED
    from eval.metrics import far_frr
except ImportError:
    from config import FAR_TARGET, FRR_TARGET, RESULTS_DIR, SEED
    from metrics import far_frr

SCORES_COLUMNS = {"label", "face_score", "fp_score"}
DEFAULT_SCORES_PATH = RESULTS_DIR / "scores_dev.csv"
DEFAULT_METADATA_PATH = RESULTS_DIR / "threshold_calibration.json"


@dataclass(frozen=True)
class CalibrationResult:
    t_low: float
    t_high: float
    far_at_t_high: float
    frr_at_t_low: float
    far_target_requested: float
    far_target_effective: float
    frr_target: float
    frr_target_effective: float
    delta: float
    thresholds_version: str
    dev_size: int
    genuine_pairs: int
    impostor_pairs: int
    thresholds_path: Path
    metadata_path: Path


def _validate_target(value: float, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{name} doit être un nombre entre 0 et 1.")
    target = float(value)
    if not math.isfinite(target) or not 0.0 <= target <= 1.0:
        raise ValueError(f"{name} doit être un nombre entre 0 et 1.")
    return target


def _read_fused_scores(
    scores_path: Path,
) -> tuple[list[float], list[float]]:
    if scores_path.name != "scores_dev.csv":
        raise ValueError("Le calibrage exige le fichier canonique scores_dev.csv.")

    genuine: list[float] = []
    impostor: list[float] = []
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
                raise ValueError(f"Label invalide à la ligne {line_number}.")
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

            fused_score = fuse_scores(face_score, fingerprint_score).score
            (genuine if label == "genuine" else impostor).append(fused_score)

    if not genuine or not impostor:
        raise ValueError("Le jeu dev doit contenir des paires genuines et imposteurs.")
    return genuine, impostor


def _effective_target(requested: float, resolution: float) -> float:
    """Porte une cible non nulle à la résolution empirique si nécessaire.

    Une cible nulle reste exacte ; sinon, le plus petit taux non nul
    observable sur l'échantillon est 1 / effectif.
    """
    if requested <= 0.0:
        return requested
    return max(requested, resolution)


def _select_t_high(
    genuine: list[float],
    impostor: list[float],
    target_far: float,
) -> tuple[float, float]:
    """Plus petit seuil tel que FAR <= target_far (acceptation si score >= seuil)."""
    candidates = {0.0, 1.0}
    for score in impostor:
        candidates.add(score)
        above_score = math.nextafter(score, math.inf)
        if above_score <= 1.0:
            candidates.add(above_score)

    thresholds = sorted(candidates)
    far_rates, _ = far_frr(genuine, impostor, thresholds)
    feasible = [
        (float(threshold), float(far))
        for threshold, far in zip(thresholds, far_rates, strict=True)
        if far <= target_far
    ]
    if not feasible:
        raise ValueError(
            "Aucun t_high dans [0, 1] ne respecte la cible FAR effective."
        )
    return min(feasible, key=lambda item: item[0])


def _select_t_low(
    genuine: list[float],
    impostor: list[float],
    t_high: float,
    target_frr: float,
) -> tuple[float, float]:
    """Plus grand seuil < t_high tel que FRR <= target_frr."""
    if t_high <= 0.0:
        raise ValueError("Aucun couple t_low < t_high valide n'est disponible.")

    greatest_value_below_high = math.nextafter(t_high, -math.inf)
    candidates = {
        0.0,
        greatest_value_below_high,
        *(score for score in genuine if score < t_high),
    }
    thresholds = sorted(
        threshold for threshold in candidates if 0.0 <= threshold < t_high
    )
    _, frr_rates = far_frr(genuine, impostor, thresholds)
    feasible = [
        (float(threshold), float(frr))
        for threshold, frr in zip(thresholds, frr_rates, strict=True)
        if frr <= target_frr
    ]
    if not feasible:
        raise ValueError(
            "Aucun t_low < t_high ne respecte la cible FRR demandée."
        )
    return max(feasible, key=lambda item: item[0])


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


def calibrate_thresholds(
    split: str,
    *,
    scores_path: Path = DEFAULT_SCORES_PATH,
    thresholds_path: Path = DEFAULT_THRESHOLDS_PATH,
    metadata_path: Path = DEFAULT_METADATA_PATH,
    far_target: float = FAR_TARGET,
    frr_target: float = FRR_TARGET,
    seed: int = SEED,
) -> CalibrationResult:
    """Calibrate t_high and t_low from fused development scores only."""
    if split != "dev":
        raise ValueError("Threshold calibration is restricted to the dev split.")
    if type(seed) is not int or seed < 0:
        raise ValueError("seed doit être un entier positif ou nul.")

    requested_far = _validate_target(far_target, "FAR_TARGET")
    target_frr = _validate_target(frr_target, "FRR_TARGET")
    scores_path = Path(scores_path)
    thresholds_path = Path(thresholds_path)
    metadata_path = Path(metadata_path)

    genuine, impostor = _read_fused_scores(scores_path)
    fusion_config = load_fusion_config()
    current_thresholds = load_thresholds(thresholds_path)

    far_resolution = 1.0 / len(impostor)
    frr_resolution = 1.0 / len(genuine)
    effective_far = _effective_target(requested_far, far_resolution)
    effective_frr = _effective_target(target_frr, frr_resolution)
    t_high, far_at_t_high = _select_t_high(
        genuine,
        impostor,
        effective_far,
    )
    t_low, frr_at_t_low = _select_t_low(
        genuine,
        impostor,
        t_high,
        effective_frr,
    )

    dev_size = len(genuine) + len(impostor)
    tuning_date = datetime.now(UTC).date().isoformat()
    thresholds_version = f"dev-calibrated-{tuning_date}"
    updated_thresholds = current_thresholds.model_dump(mode="json")
    updated_thresholds.update(
        {
            "t_low": t_low,
            "t_high": t_high,
            "version": thresholds_version,
            "provisional": False,
        }
    )
    validated_thresholds = Thresholds.model_validate(updated_thresholds)
    thresholds_content = json.dumps(
        validated_thresholds.model_dump(mode="json"),
        ensure_ascii=False,
        indent=2,
    ) + "\n"

    limitations = (
        f"Calibrage exploratoire sur DEV uniquement ({dev_size} paires : "
        f"{len(genuine)} genuines, {len(impostor)} imposteurs; "
        f"résolution FAR={far_resolution:.6f}, FRR={frr_resolution:.6f}). "
        "Les cibles effectives sont adaptées à la résolution empirique si "
        "nécessaire et ne garantissent pas les taux de généralisation. "
        "La marge delta reste provisoire (T18.8 ne fournit pas de marge "
        "delta calibrée); seuils non validés pour la production et non gelés "
        "avant T21.1."
    )
    metadata: dict[str, Any] = {
        "date": tuning_date,
        "seed": seed,
        "split": "dev",
        "dev_only": True,
        "thresholds_version": validated_thresholds.version,
        "far_target_requested": requested_far,
        "far_target_effective": effective_far,
        "far_target_adjusted": effective_far > requested_far,
        "far_resolution": far_resolution,
        "frr_target": target_frr,
        "frr_target_requested": target_frr,
        "frr_target_effective": effective_frr,
        "frr_target_adjusted": effective_frr > target_frr,
        "frr_resolution": frr_resolution,
        "t_low": t_low,
        "t_high": t_high,
        "far_at_t_high": far_at_t_high,
        "frr_at_t_low": frr_at_t_low,
        "dev_size": dev_size,
        "genuine_pairs": len(genuine),
        "impostor_pairs": len(impostor),
        "fusion_version": fusion_config.version,
        "fusion_provisional": fusion_config.provisional,
        "delta": current_thresholds.delta,
        "delta_provisional": True,
        "delta_note": (
            "T18.8 ne fournit pas de marge delta calibrée; valeur provisoire "
            "conservée depuis la configuration existante."
        ),
        "single_modality_bump": current_thresholds.single_modality_bump,
        "provisional": validated_thresholds.provisional,
        "low_sample_size": True,
        "production_ready": False,
        "limitations": limitations,
    }
    metadata_content = json.dumps(metadata, ensure_ascii=False, indent=2) + "\n"

    _write_outputs(
        [
            (metadata_path, metadata_content),
            (thresholds_path, thresholds_content),
        ]
    )

    return CalibrationResult(
        t_low=t_low,
        t_high=t_high,
        far_at_t_high=far_at_t_high,
        frr_at_t_low=frr_at_t_low,
        far_target_requested=requested_far,
        far_target_effective=effective_far,
        frr_target=target_frr,
        frr_target_effective=effective_frr,
        delta=current_thresholds.delta,
        thresholds_version=validated_thresholds.version,
        dev_size=dev_size,
        genuine_pairs=len(genuine),
        impostor_pairs=len(impostor),
        thresholds_path=thresholds_path,
        metadata_path=metadata_path,
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Calibre les seuils de décision sur le split de développement."
    )
    parser.add_argument("--split", required=True)
    parser.add_argument("--scores", type=Path, default=DEFAULT_SCORES_PATH)
    parser.add_argument("--thresholds-out", type=Path, default=DEFAULT_THRESHOLDS_PATH)
    parser.add_argument("--metadata-out", type=Path, default=DEFAULT_METADATA_PATH)
    args = parser.parse_args()

    result = calibrate_thresholds(
        args.split,
        scores_path=args.scores,
        thresholds_path=args.thresholds_out,
        metadata_path=args.metadata_out,
    )
    print(
        f"Seuils calibrés : t_low={result.t_low:.6f}, "
        f"t_high={result.t_high:.6f}, FAR={result.far_at_t_high:.6f}, "
        f"FRR={result.frr_at_t_low:.6f}, "
        f"cibles effectives FAR={result.far_target_effective:.6f}, "
        f"FRR={result.frr_target_effective:.6f}"
    )


if __name__ == "__main__":
    main()

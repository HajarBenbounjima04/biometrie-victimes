"""Generation of ROC, DET, and threshold-error plots for evaluation scores."""

from __future__ import annotations

import argparse
import csv
import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt

from backend.app.biometrics.fusion import fuse_scores, load_fusion_config

try:
    from eval.config import RESULTS_DIR
    from eval.dataset import SPLITS
    from eval.metrics import det_points, far_frr, roc_points
except ImportError:
    from config import RESULTS_DIR
    from dataset import SPLITS
    from metrics import det_points, far_frr, roc_points

SCORES_COLUMNS = {"label", "face_score", "fp_score"}
DEFAULT_FIGURES_DIR = RESULTS_DIR / "figures"
OUTPUT_FILENAMES = {
    "roc": "roc_{split}.png",
    "det": "det_{split}.png",
    "far_frr": "far_frr_threshold_{split}.png",
}


def _read_scores(
    split: str,
    scores_path: Path,
) -> dict[str, tuple[list[float], list[float]]]:
    expected_name = f"scores_{split}.csv"
    if scores_path.name != expected_name:
        raise ValueError(f"Le split '{split}' exige le fichier {expected_name}.")

    genuine: dict[str, list[float]] = {
        "Visage": [],
        "Empreinte": [],
        "Fusion": [],
    }
    impostor: dict[str, list[float]] = {
        "Visage": [],
        "Empreinte": [],
        "Fusion": [],
    }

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

            target = genuine if label == "genuine" else impostor
            target["Visage"].append(face_score)
            target["Empreinte"].append(fingerprint_score)
            target["Fusion"].append(
                fuse_scores(face_score, fingerprint_score).score
            )

    if not genuine["Visage"] or not impostor["Visage"]:
        raise ValueError("Le jeu doit contenir des paires genuines et imposteurs.")

    return {
        modality: (genuine[modality], impostor[modality])
        for modality in genuine
    }


def _threshold_grid(genuine: list[float], impostor: list[float]) -> list[float]:
    unique_scores = sorted(set(genuine + impostor))
    return [
        math.nextafter(unique_scores[0], -math.inf),
        *unique_scores,
        math.nextafter(unique_scores[-1], math.inf),
    ]


def _save_figure(figure: plt.Figure, output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    figure.tight_layout()
    figure.savefig(output_path, dpi=150, format="png")
    plt.close(figure)


def plot_evaluation_curves(
    split: str,
    *,
    scores_path: Path | None = None,
    figures_dir: Path = DEFAULT_FIGURES_DIR,
    frozen: bool = False,
) -> dict[str, Path]:
    """Plot all requested curves for one generated score split."""
    if split not in SPLITS:
        raise ValueError(
            f"Split invalide : {split}. Valeurs attendues : {', '.join(SPLITS)}."
        )
    if frozen:
        try:
            from eval.freeze_guard import validate_frozen_configs
        except ImportError:  # pragma: no cover
            from freeze_guard import validate_frozen_configs
        validate_frozen_configs()

    scores_path = (
        Path(scores_path)
        if scores_path is not None
        else RESULTS_DIR / f"scores_{split}.csv"
    )
    modality_scores = _read_scores(split, scores_path)
    fusion_config = load_fusion_config()
    fusion_label = (
        "Fusion (configuration provisoire)"
        if fusion_config.provisional
        else "Fusion"
    )
    labels = {
        "Visage": "Visage",
        "Empreinte": "Empreinte",
        "Fusion": fusion_label,
    }
    figures_dir = Path(figures_dir)
    output_paths = {
        name: figures_dir / filename.format(split=split)
        for name, filename in OUTPUT_FILENAMES.items()
    }

    roc_figure, roc_axis = plt.subplots()
    for modality, (genuine, impostor) in modality_scores.items():
        far, true_positive_rate = roc_points(genuine, impostor)
        roc_axis.plot(far, true_positive_rate, label=labels[modality])
    roc_axis.set(
        title=f"Courbe ROC — {split}",
        xlabel="Taux de fausses acceptations (FAR)",
        ylabel="Taux de vrais positifs (TVP)",
        xlim=(0.0, 1.0),
        ylim=(0.0, 1.0),
    )
    roc_axis.grid(True, linestyle="--", alpha=0.4)
    roc_axis.legend(title="Modalité")
    _save_figure(roc_figure, output_paths["roc"])

    det_figure, det_axis = plt.subplots()
    for modality, (genuine, impostor) in modality_scores.items():
        far, false_reject_rate = det_points(genuine, impostor)
        det_axis.plot(far, false_reject_rate, label=labels[modality])
    det_axis.set(
        title=f"Courbe DET — {split}",
        xlabel="Taux de fausses acceptations (FAR)",
        ylabel="Taux de faux rejets (FRR)",
        xlim=(0.0, 1.0),
        ylim=(0.0, 1.0),
    )
    det_axis.grid(True, linestyle="--", alpha=0.4)
    det_axis.legend(title="Modalité")
    _save_figure(det_figure, output_paths["det"])

    rates_figure, rates_axis = plt.subplots()
    for modality, (genuine, impostor) in modality_scores.items():
        thresholds = _threshold_grid(genuine, impostor)
        far, false_reject_rate = far_frr(genuine, impostor, thresholds)
        rates_axis.step(
            thresholds,
            far,
            where="post",
            label=f"{labels[modality]} — FAR",
        )
        rates_axis.step(
            thresholds,
            false_reject_rate,
            where="post",
            linestyle="--",
            label=f"{labels[modality]} — FRR",
        )
    rates_axis.set(
        title=f"FAR et FRR selon le seuil — {split}",
        xlabel="Seuil de similarité",
        ylabel="Taux d'erreur",
    )
    rates_axis.grid(True, linestyle="--", alpha=0.4)
    rates_axis.legend(title="Modalité et taux")
    _save_figure(rates_figure, output_paths["far_frr"])

    return output_paths


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Trace les courbes biométriques du split choisi."
    )
    parser.add_argument("--split", choices=SPLITS, default="dev")
    parser.add_argument("--scores", type=Path)
    parser.add_argument("--figures-dir", type=Path, default=DEFAULT_FIGURES_DIR)
    parser.add_argument(
        "--frozen",
        action="store_true",
        help="Vérifie que les configurations correspondent au gel T21.1.",
    )
    args = parser.parse_args()

    output_paths = plot_evaluation_curves(
        args.split,
        scores_path=args.scores,
        figures_dir=args.figures_dir,
        frozen=args.frozen,
    )
    for plot_name, output_path in output_paths.items():
        print(f"Courbe {plot_name} écrite : {output_path}")


if __name__ == "__main__":
    main()

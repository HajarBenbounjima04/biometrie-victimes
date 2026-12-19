"""Comparaison visage, empreinte et fusion sur les scores TEST gelés."""

from __future__ import annotations

import argparse
import csv
import io
import json
import math
import os
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

try:
    from eval.config import SEED
    from eval.freeze_guard import (
        CALIBRATION_METADATA_PATH,
        TEST_RESULTS_DIR,
        validate_frozen_configs,
    )
    from eval.metrics import det_points, roc_points
    from eval.test_evaluation import (
        MODALITY_LABELS,
        TestScores,
        load_test_scores,
        verification_metrics,
    )
except ImportError:  # pragma: no cover - exécution depuis eval/
    from config import SEED
    from freeze_guard import (
        CALIBRATION_METADATA_PATH,
        TEST_RESULTS_DIR,
        validate_frozen_configs,
    )
    from metrics import det_points, roc_points
    from test_evaluation import (
        MODALITY_LABELS,
        TestScores,
        load_test_scores,
        verification_metrics,
    )

from app.decision.thresholds import load_thresholds

DEFAULT_SCORES_PATH = TEST_RESULTS_DIR / "scores_test.csv"
DEFAULT_OUTPUT_DIR = TEST_RESULTS_DIR
DEFAULT_FIGURES_DIR = TEST_RESULTS_DIR / "figures"
DEFAULT_BOOTSTRAP_DRAWS = 1_000
MIN_VALID_REPLICATE_FRACTION = 0.9
CONFIDENCE_LEVEL = 0.95
MODALITY_DISPLAY_NAMES = {
    "face": "Visage",
    "fingerprint": "Empreinte",
    "fusion": "Fusion",
}
METRIC_KEYS = (
    "eer",
    "auc",
    "far_at_t_high",
    "frr_at_t_high",
    "frr_at_far_target",
)
CSV_COLUMNS = (
    "modality",
    *METRIC_KEYS,
    "eer_ci_low",
    "eer_ci_high",
    "auc_ci_low",
    "auc_ci_high",
    "far_at_t_high_ci_low",
    "far_at_t_high_ci_high",
    "frr_at_t_high_ci_low",
    "frr_at_t_high_ci_high",
    "frr_at_far_target_ci_low",
    "frr_at_far_target_ci_high",
    "eer_gain_vs_face",
    "eer_gain_vs_fingerprint",
    "eer_gain_vs_best_single",
    "eer_difference_vs_best_single",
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


def _relative_eer_reduction(
    reference_eer: float,
    candidate_eer: float,
) -> float | None:
    if reference_eer == 0.0:
        return None
    return (reference_eer - candidate_eer) / reference_eer


def _percentile(values: Sequence[float], probability: float) -> float | None:
    if not values:
        return None
    return float(np.percentile(np.asarray(values, dtype=np.float64), probability * 100.0))


def _subject_bootstrap(
    scores: TestScores,
    *,
    t_high: float,
    far_target: float,
    draws: int,
    seed: int,
) -> dict[str, Any]:
    """Bootstrap par sujet : rééchantillonne les identités avec remise.

    Une paire genuines d'un sujet est répétée selon le nombre de tirages de ce
    sujet. Une paire imposteurs entre deux sujets est répétée selon le produit
    des tirages des deux sujets, afin de préserver la dépendance des paires
    partageant un sujet. Les tirages sans paire genuines ou sans paire
    imposteurs sont comptés comme indéfinis et ne sont jamais remplacés par une
    valeur artificielle.
    """
    all_subjects = sorted(
        {pair.subject_a for pair in scores.pairs}
        | {pair.subject_b for pair in scores.pairs}
    )
    genuine_subjects = sorted(
        {pair.subject_a for pair in scores.pairs if pair.label == "genuine"}
    )
    impostor_subjects = sorted(
        {
            subject
            for pair in scores.pairs
            if pair.label == "impostor"
            for subject in (pair.subject_a, pair.subject_b)
        }
    )
    rng = np.random.default_rng(seed)
    metric_samples: dict[str, dict[str, list[float]]] = {
        label: {metric: [] for metric in METRIC_KEYS}
        for label in MODALITY_LABELS
    }
    valid_replicates = 0
    undefined_replicates = 0
    subject_count = len(all_subjects)

    for _ in range(draws):
        counts = {subject: 0 for subject in all_subjects}
        for _ in range(subject_count):
            chosen_index = int(rng.integers(0, subject_count))
            counts[all_subjects[chosen_index]] += 1

        replicated: dict[str, tuple[list[float], list[float]]] = {
            label: ([], []) for label in MODALITY_LABELS
        }
        for pair in scores.pairs:
            if pair.label == "genuine":
                weight = counts[pair.subject_a]
            else:
                weight = counts[pair.subject_a] * counts[pair.subject_b]
            if weight <= 0:
                continue
            modality_scores = {
                "face": pair.face_score,
                "fingerprint": pair.fp_score,
                "fusion": pair.fusion_score,
            }
            for label, score in modality_scores.items():
                replicated[label][0 if pair.label == "genuine" else 1].extend(
                    [score] * weight
                )

        if not replicated["face"][0] or not replicated["face"][1]:
            undefined_replicates += 1
            continue
        valid_replicates += 1
        for label in MODALITY_LABELS:
            genuine_scores, impostor_scores = replicated[label]
            metrics = verification_metrics(
                genuine_scores,
                impostor_scores,
                t_high=t_high,
                far_target=far_target,
            )
            for metric in METRIC_KEYS:
                metric_samples[label][metric].append(metrics[metric])

    minimum_valid = math.ceil(draws * MIN_VALID_REPLICATE_FRACTION)
    reason: str | None = None
    if len(genuine_subjects) < 2:
        reason = (
            "Un seul sujet fournit toutes les paires genuines : la variabilité "
            "inter-sujets des paires genuines n'est pas estimable."
        )
    elif len(impostor_subjects) < 2:
        reason = (
            "Moins de deux sujets contribuent aux paires imposteurs : la "
            "variabilité inter-sujets des imposteurs n'est pas estimable."
        )
    elif valid_replicates < minimum_valid:
        reason = (
            "Trop peu de rééchantillonnages par sujet contiennent à la fois des "
            "paires genuines et imposteurs."
        )
    ci_available = reason is None
    return {
        "draws": draws,
        "seed": seed,
        "valid_replicates": valid_replicates,
        "undefined_replicates": undefined_replicates,
        "minimum_valid_replicates": minimum_valid,
        "subject_count": subject_count,
        "genuine_subject_count": len(genuine_subjects),
        "impostor_subject_count": len(impostor_subjects),
        "confidence_level": CONFIDENCE_LEVEL,
        "ci_available": ci_available,
        "reason": reason,
        "metric_samples": metric_samples,
    }


def _bootstrap_interval(
    values: Sequence[float],
    *,
    ci_available: bool,
) -> tuple[float | None, float | None]:
    if not ci_available:
        return None, None
    alpha = (1.0 - CONFIDENCE_LEVEL) / 2.0
    return _percentile(values, alpha), _percentile(values, 1.0 - alpha)


def compare_modalities(
    scores_path: Path = DEFAULT_SCORES_PATH,
    *,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    figures_dir: Path = DEFAULT_FIGURES_DIR,
    calibration_metadata_path: Path = CALIBRATION_METADATA_PATH,
    bootstrap_draws: int = DEFAULT_BOOTSTRAP_DRAWS,
    seed: int = SEED,
    far_target: float | None = None,
    validate_freeze: bool = True,
) -> dict[str, Any]:
    """Calcule la comparaison des modalités et écrit CSV, Markdown et figures."""
    if type(bootstrap_draws) is not int or bootstrap_draws < 1:
        raise ValueError("bootstrap_draws doit être un entier strictement positif.")
    if type(seed) is not int or seed < 0:
        raise ValueError("seed doit être un entier positif ou nul.")
    if validate_freeze:
        _, thresholds = validate_frozen_configs()
    else:
        thresholds = load_thresholds()
    if far_target is None:
        metadata = json.loads(
            Path(calibration_metadata_path).read_text(encoding="utf-8")
        )
        if metadata.get("thresholds_version") != thresholds.version:
            raise ValueError("Métadonnées de calibration incompatibles avec le gel.")
        if not math.isclose(
            float(metadata["t_high"]),
            thresholds.t_high,
            rel_tol=0.0,
            abs_tol=1e-15,
        ):
            raise ValueError("Seuil t_high des métadonnées différent du seuil figé.")
        far_target = float(metadata["far_target_effective"])
    if not math.isfinite(far_target) or not 0.0 <= far_target <= 1.0:
        raise ValueError("La cible FAR doit être un nombre fini dans [0, 1].")

    scores = load_test_scores(scores_path, validate_freeze=validate_freeze)
    modality_arrays = scores.by_modality()
    point_metrics = {
        label: verification_metrics(
            genuine,
            impostor,
            t_high=thresholds.t_high,
            far_target=far_target,
        )
        for label, (genuine, impostor) in modality_arrays.items()
    }
    bootstrap = _subject_bootstrap(
        scores,
        t_high=thresholds.t_high,
        far_target=far_target,
        draws=bootstrap_draws,
        seed=seed,
    )
    best_single_label = min(
        ("face", "fingerprint"),
        key=lambda label: point_metrics[label]["eer"],
    )
    best_single_eer = point_metrics[best_single_label]["eer"]
    fusion_eer = point_metrics["fusion"]["eer"]

    rows: list[dict[str, object]] = []
    for label in MODALITY_LABELS:
        metrics = point_metrics[label]
        row: dict[str, object] = {"modality": label, **metrics}
        for metric in METRIC_KEYS:
            values = bootstrap["metric_samples"][label][metric]
            ci_low, ci_high = _bootstrap_interval(
                values, ci_available=bootstrap["ci_available"]
            )
            row[f"{metric}_ci_low"] = ci_low
            row[f"{metric}_ci_high"] = ci_high
        if label == "fusion":
            row["eer_gain_vs_face"] = _relative_eer_reduction(
                point_metrics["face"]["eer"], fusion_eer
            )
            row["eer_gain_vs_fingerprint"] = _relative_eer_reduction(
                point_metrics["fingerprint"]["eer"], fusion_eer
            )
            row["eer_gain_vs_best_single"] = _relative_eer_reduction(
                best_single_eer, fusion_eer
            )
            row["eer_difference_vs_best_single"] = fusion_eer - best_single_eer
        else:
            row["eer_gain_vs_face"] = None
            row["eer_gain_vs_fingerprint"] = None
            row["eer_gain_vs_best_single"] = None
            row["eer_difference_vs_best_single"] = None
        rows.append(row)

    output_dir = Path(output_dir)
    figures_dir = Path(figures_dir)
    csv_path = output_dir / "comparison.csv"
    markdown_path = output_dir / "comparison.md"
    roc_path = figures_dir / "comparison_roc.png"
    det_path = figures_dir / "comparison_det.png"

    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(
        buffer, fieldnames=list(CSV_COLUMNS), lineterminator="\n"
    )
    writer.writeheader()
    for row in rows:
        writer.writerow(
            {
                column: (
                    ""
                    if row.get(column) is None
                    else row.get(column)
                )
                for column in CSV_COLUMNS
            }
        )
    _atomic_write(csv_path, buffer.getvalue())

    figures: dict[str, Path] = {}
    roc_figure, roc_axis = plt.subplots()
    det_figure, det_axis = plt.subplots()
    for label in MODALITY_LABELS:
        genuine, impostor = modality_arrays[label]
        display_name = MODALITY_DISPLAY_NAMES[label]
        far, true_positive_rate = roc_points(genuine, impostor)
        roc_axis.plot(far, true_positive_rate, label=display_name)
        far_det, false_reject_rate = det_points(genuine, impostor)
        det_axis.plot(far_det, false_reject_rate, label=display_name)
    roc_axis.set(
        title=(
            "Comparaison ROC — TEST "
            f"({scores.sample_count} échantillons, "
            f"{scores.genuine_pairs} genuines, "
            f"{scores.impostor_pairs} imposteurs)"
        ),
        xlabel="Taux de fausses acceptations (FAR)",
        ylabel="Taux de vrais positifs (TVP)",
        xlim=(0.0, 1.0),
        ylim=(0.0, 1.0),
    )
    roc_axis.grid(True, linestyle="--", alpha=0.4)
    roc_axis.legend(title="Modalité")
    det_axis.set(
        title=(
            "Comparaison DET — TEST "
            f"({scores.sample_count} échantillons, "
            f"{scores.genuine_pairs} genuines, "
            f"{scores.impostor_pairs} imposteurs)"
        ),
        xlabel="Taux de fausses acceptations (FAR)",
        ylabel="Taux de faux rejets (FRR)",
        xlim=(0.0, 1.0),
        ylim=(0.0, 1.0),
    )
    det_axis.grid(True, linestyle="--", alpha=0.4)
    det_axis.legend(title="Modalité")
    for figure, path in ((roc_figure, roc_path), (det_figure, det_path)):
        path.parent.mkdir(parents=True, exist_ok=True)
        figure.tight_layout()
        figure.savefig(path, dpi=150, format="png")
        plt.close(figure)
        figures[path.name] = path

    md_lines = [
        "# Comparaison visage, empreinte et fusion — split TEST gelé",
        "",
        ("Généré à partir de `eval/results/test/scores_test.csv` avec les "
        "paramètres figés T21.1. Aucune donnée brute d'identité n'est incluse."),
        "",
        "## Effectif et seuils",
        "",
        f"- Échantillons valides : `{scores.sample_count}`",
        f"- Paires genuines : `{scores.genuine_pairs}`",
        f"- Paires imposteurs : `{scores.impostor_pairs}`",
        f"- `t_high` figé : `{thresholds.t_high}`",
        f"- FAR cible effective (calibration DEV) : `{far_target}`",
        "",
        "## Métriques de vérification",
        "",
        ("| Modalité | EER | AUC | FAR à t_high | FRR à t_high | "
        "FRR à FAR cible |"),
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for row in rows:
        md_lines.append(
            f"| {MODALITY_DISPLAY_NAMES[str(row['modality'])]} | "
            f"{float(row['eer']):.6f} | {float(row['auc']):.6f} | "
            f"{float(row['far_at_t_high']):.6f} | "
            f"{float(row['frr_at_t_high']):.6f} | "
            f"{float(row['frr_at_far_target']):.6f} |"
        )

    md_lines.extend(
        [
            "",
            "## Intervalles de confiance par bootstrap sujet",
            "",
            (f"Bootstrap non paramétrique par sujet : `{bootstrap['draws']}` "
            f"tirages, graine `{bootstrap['seed']}`. Rééchantillonnage des "
            f"`{bootstrap['subject_count']}` sujets avec remise ; les paires "
            "partageant un sujet sont conservées comme dépendantes. Tirages "
            f"valides : `{bootstrap['valid_replicates']}` ; tirages indéfinis "
            f"(absence de paires genuines ou imposteurs) : "
            f"`{bootstrap['undefined_replicates']}`."),
            "",
        ]
    )
    if bootstrap["ci_available"]:
        md_lines.extend(
            [
                "Intervalles de confiance à 95 % (percentiles 2,5 % et 97,5 %) :",
                "",
                "| Modalité | EER IC95 | AUC IC95 |",
                "| --- | --- | --- |",
            ]
        )
        for row in rows:
            md_lines.append(
                f"| {MODALITY_DISPLAY_NAMES[str(row['modality'])]} | "
                f"[{float(row['eer_ci_low']):.6f}, "
                f"{float(row['eer_ci_high']):.6f}] | "
                f"[{float(row['auc_ci_low']):.6f}, "
                f"{float(row['auc_ci_high']):.6f}] |"
            )
    else:
        md_lines.extend(
            [
                ("**Intervalles de confiance non rapportés (N/A)** : "
                f"{bootstrap['reason']}"),
                "",
                ("Les échantillons bootstrap valides sont insuffisants ou "
                "dégénérés pour estimer une variabilité inter-sujets fiable ; "
                "aucune précision statistique n'est revendiquée. Les colonnes "
                "d'intervalle de `comparison.csv` restent vides."),
            ]
        )

    md_lines.extend(
        [
            "",
            "## Gain de fusion (réduction relative de l'EER)",
            "",
            (f"- Meilleure modalité seule : "
            f"`{MODALITY_DISPLAY_NAMES[best_single_label]}` "
            f"(EER = `{best_single_eer:.6f}`)."),
            (f"- EER fusion : `{fusion_eer:.6f}` ; différence absolue vs "
            f"meilleure modalité seule : "
            f"`{fusion_eer - best_single_eer:.6f}`."),
            "- Réduction relative vs visage : "
            + (
                "indéterminée (EER visage nulle)"
                if _relative_eer_reduction(
                    point_metrics["face"]["eer"], fusion_eer
                )
                is None
                else f"`{_relative_eer_reduction(point_metrics['face']['eer'], fusion_eer):.6f}`"
            )
            + ".",
            "- Réduction relative vs empreinte : "
            + (
                "indéterminée (EER empreinte nulle)"
                if _relative_eer_reduction(
                    point_metrics["fingerprint"]["eer"], fusion_eer
                )
                is None
                else f"`{_relative_eer_reduction(point_metrics['fingerprint']['eer'], fusion_eer):.6f}`"
            )
            + ".",
            "- Réduction relative vs meilleure modalité seule : "
            + (
                "indéterminée (EER de référence nulle)"
                if _relative_eer_reduction(best_single_eer, fusion_eer) is None
                else f"`{_relative_eer_reduction(best_single_eer, fusion_eer):.6f}`"
            )
            + ".",
            "",
        ]
    )
    if fusion_eer >= best_single_eer:
        md_lines.append(
            "**Constat** : sur cet échantillon TEST, la fusion n'améliore pas "
            "l'EER par rapport à la meilleure modalité seule. Les causes "
            "possibles incluent le très faible effectif, la résolution "
            "empirique grossière (une erreur vaut `1/N_genuines` ou "
            "`1/N_imposteurs`), le plancher EER déjà atteint par le visage, et "
            "des poids et seuils calibrés uniquement sur DEV. Ce résultat ne "
            "doit pas être interprété comme une preuve d'absence de gain."
        )
    else:
        md_lines.append(
            "**Constat** : la fusion réduit l'EER sur cet échantillon TEST, "
            "mais l'effectif est très faible et les intervalles de confiance "
            "doivent être vérifiés avant toute conclusion."
        )
    md_lines.extend(
        [
            "",
            "## Limites",
            "",
            ("- Effectif TEST extrêmement réduit ; les paires sont corrélées au "
            "sein des sujets et des échantillons."),
            ("- Les chiffres sont descriptifs et ne constituent pas une "
            "validation de généralisation."),
            "- Aucun paramètre n'a été réglé ou modifié sur TEST.",
            "",
        ]
    )
    _atomic_write(markdown_path, "\n".join(md_lines))

    return {
        "rows": rows,
        "bootstrap": {
            key: value
            for key, value in bootstrap.items()
            if key != "metric_samples"
        },
        "scores": {
            "sample_count": scores.sample_count,
            "genuine_pairs": scores.genuine_pairs,
            "impostor_pairs": scores.impostor_pairs,
        },
        "t_high": thresholds.t_high,
        "far_target_effective": far_target,
        "best_single_modality": best_single_label,
        "best_single_eer": best_single_eer,
        "fusion_eer": fusion_eer,
        "fusion_improves_eer_over_best_single": fusion_eer < best_single_eer,
        "paths": {
            "csv": str(csv_path),
            "markdown": str(markdown_path),
            "roc": str(roc_path),
            "det": str(det_path),
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Compare visage, empreinte et fusion sur le split TEST gelé."
    )
    parser.add_argument("--scores", type=Path, default=DEFAULT_SCORES_PATH)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--figures-dir", type=Path, default=DEFAULT_FIGURES_DIR)
    parser.add_argument(
        "--calibration-metadata", type=Path, default=CALIBRATION_METADATA_PATH
    )
    parser.add_argument("--bootstrap", type=int, default=DEFAULT_BOOTSTRAP_DRAWS)
    parser.add_argument("--seed", type=int, default=SEED)
    args = parser.parse_args()

    result = compare_modalities(
        args.scores,
        output_dir=args.output_dir,
        figures_dir=args.figures_dir,
        calibration_metadata_path=args.calibration_metadata,
        bootstrap_draws=args.bootstrap,
        seed=args.seed,
    )
    print(f"Comparaison écrite : {result['paths']['csv']}")
    print(f"Rapport écrit : {result['paths']['markdown']}")
    print(
        "Bootstrap sujet : "
        f"{result['bootstrap']['valid_replicates']}/"
        f"{result['bootstrap']['draws']} tirages valides ; "
        f"IC disponibles : {result['bootstrap']['ci_available']}"
    )


if __name__ == "__main__":
    main()

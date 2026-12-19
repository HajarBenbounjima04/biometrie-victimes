"""Scénario d'attaque mono-modalité sur les scores TEST gelés (T21.7).

Mesure exclusivement expérimentale, au niveau des scores : un attaquant
possède une modalité authentique de la victime (visage ou empreinte) et
présente une autre modalité imposteur. Les cas de référence (deux modalités
authentiques, deux modalités imposteur) sont rapportés séparément, pour chaque
réglage de poids.

Ce scénario ne simule pas une attaque de présentation physique et ne mesure
pas la résistance au spoofing : le liveness n'est pas implémenté en V1. Les
paramètres gelés T21.1 ne sont jamais modifiés ; les seuils restent ceux du gel
pour tous les réglages de poids (analyse illustrative des poids uniquement).
"""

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

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

try:
    from eval.config import SEED
    from eval.freeze_guard import (
        FUSION_CONFIG_PATH,
        TEST_RESULTS_DIR,
        THRESHOLDS_CONFIG_PATH,
        validate_frozen_configs,
    )
    from eval.test_evaluation import TestScores, load_test_scores
except ImportError:  # pragma: no cover - exécution depuis eval/
    from config import SEED
    from freeze_guard import (
        FUSION_CONFIG_PATH,
        TEST_RESULTS_DIR,
        THRESHOLDS_CONFIG_PATH,
        validate_frozen_configs,
    )
    from test_evaluation import TestScores, load_test_scores

from app.biometrics.fusion import MinMaxNormalizer
from app.biometrics.fusion.config import load_fusion_config
from app.decision.thresholds import Thresholds, load_thresholds

DEFAULT_SCORES_PATH = TEST_RESULTS_DIR / "scores_test.csv"
DEFAULT_OUTPUT_DIR = TEST_RESULTS_DIR
DEFAULT_FIGURES_DIR = TEST_RESULTS_DIR / "figures"
WEIGHT_STEPS = 20
SCENARIO_KEYS = (
    "attack_face_genuine_fingerprint_impostor",
    "attack_face_impostor_fingerprint_genuine",
    "reference_genuine_both",
    "reference_impostor_both",
)
CSV_COLUMNS = (
    "w_face",
    "w_fingerprint",
    *(f"{key}_accept_rate" for key in SCENARIO_KEYS),
    "attack_face_genuine_fingerprint_impostor_accept_or_review_rate",
    "attack_face_impostor_fingerprint_genuine_accept_or_review_rate",
    "reference_genuine_both_accept_or_review_rate",
    "reference_impostor_both_accept_or_review_rate",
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


def weight_settings(steps: int = WEIGHT_STEPS) -> list[tuple[float, float]]:
    """Retourne les réglages (w_face, w_fingerprint) de 0 à 1 par pas de 1/steps."""
    if type(steps) is not int or steps <= 0:
        raise ValueError("steps doit être un entier strictement positif.")
    return [
        (step / steps, (steps - step) / steps)
        for step in range(steps + 1)
    ]


def _score_trials(
    scores: Sequence[float],
    thresholds: Thresholds,
) -> dict[str, Any]:
    if not scores:
        return {
            "trials": 0,
            "accept_count": 0,
            "review_count": 0,
            "reject_count": 0,
            "accept_rate": None,
            "accept_or_review_rate": None,
            "mean_fused_score": None,
            "min_fused_score": None,
            "max_fused_score": None,
        }
    accept_count = sum(score >= thresholds.t_high for score in scores)
    review_count = sum(
        thresholds.t_low <= score < thresholds.t_high for score in scores
    )
    reject_count = len(scores) - accept_count - review_count
    return {
        "trials": len(scores),
        "accept_count": accept_count,
        "review_count": review_count,
        "reject_count": reject_count,
        "accept_rate": accept_count / len(scores),
        "accept_or_review_rate": (accept_count + review_count) / len(scores),
        "mean_fused_score": float(sum(scores) / len(scores)),
        "min_fused_score": float(min(scores)),
        "max_fused_score": float(max(scores)),
    }


def evaluate_weight_setting(
    *,
    genuine_face_scores: Sequence[float],
    impostor_face_scores: Sequence[float],
    genuine_fingerprint_scores: Sequence[float],
    impostor_fingerprint_scores: Sequence[float],
    genuine_pairs: Sequence[tuple[float, float]],
    impostor_pairs: Sequence[tuple[float, float]],
    face_normalizer: MinMaxNormalizer,
    fingerprint_normalizer: MinMaxNormalizer,
    thresholds: Thresholds,
    face_weight: float,
    fingerprint_weight: float,
) -> dict[str, Any]:
    """Évalue un réglage de poids sans modifier aucune configuration figée."""
    if not math.isclose(
        face_weight + fingerprint_weight, 1.0, rel_tol=0.0, abs_tol=1e-9
    ):
        raise ValueError("Les poids doivent totaliser 1.")
    if not 0.0 <= face_weight <= 1.0 or not 0.0 <= fingerprint_weight <= 1.0:
        raise ValueError("Les poids doivent être dans [0, 1].")

    def fused(face: float, fingerprint: float) -> float:
        value = (
            face_weight * face_normalizer.transform(face)
            + fingerprint_weight * fingerprint_normalizer.transform(fingerprint)
        )
        return min(1.0, max(0.0, value))

    attack_face_genuine = [
        fused(face, fingerprint)
        for face in genuine_face_scores
        for fingerprint in impostor_fingerprint_scores
    ]
    attack_fingerprint_genuine = [
        fused(face, fingerprint)
        for face in impostor_face_scores
        for fingerprint in genuine_fingerprint_scores
    ]
    reference_genuine = [
        fused(face, fingerprint) for face, fingerprint in genuine_pairs
    ]
    reference_impostor = [
        fused(face, fingerprint) for face, fingerprint in impostor_pairs
    ]
    return {
        "w_face": face_weight,
        "w_fingerprint": fingerprint_weight,
        "scenarios": {
            "attack_face_genuine_fingerprint_impostor": _score_trials(
                attack_face_genuine, thresholds
            ),
            "attack_face_impostor_fingerprint_genuine": _score_trials(
                attack_fingerprint_genuine, thresholds
            ),
            "reference_genuine_both": _score_trials(
                reference_genuine, thresholds
            ),
            "reference_impostor_both": _score_trials(
                reference_impostor, thresholds
            ),
        },
    }


def _extract_score_arrays(
    scores: TestScores,
) -> tuple[
    list[float],
    list[float],
    list[float],
    list[float],
    list[tuple[float, float]],
    list[tuple[float, float]],
]:
    genuine_pairs: list[tuple[float, float]] = []
    impostor_pairs: list[tuple[float, float]] = []
    for pair in scores.pairs:
        if pair.label == "genuine":
            genuine_pairs.append((pair.face_score, pair.fp_score))
        else:
            impostor_pairs.append((pair.face_score, pair.fp_score))
    return (
        [face for face, _ in genuine_pairs],
        [face for face, _ in impostor_pairs],
        [fingerprint for _, fingerprint in genuine_pairs],
        [fingerprint for _, fingerprint in impostor_pairs],
        genuine_pairs,
        impostor_pairs,
    )


def _markdown(report: dict[str, Any]) -> str:
    frozen = report["frozen_weight_summary"]
    scenario_labels = {
        "attack_face_genuine_fingerprint_impostor": (
            "Attaque : visage authentique + empreinte imposteur"
        ),
        "attack_face_impostor_fingerprint_genuine": (
            "Attaque : visage imposteur + empreinte authentique"
        ),
        "reference_genuine_both": "Référence : deux modalités authentiques",
        "reference_impostor_both": "Référence : deux modalités imposteur",
    }
    rows = "\n".join(
        "| {label} | {trials} | {accept} | {review} | {reject} | {rate:.6f} | {ar:.6f} |".format(
            label=scenario_labels[key],
            trials=frozen["scenarios"][key]["trials"],
            accept=frozen["scenarios"][key]["accept_count"],
            review=frozen["scenarios"][key]["review_count"],
            reject=frozen["scenarios"][key]["reject_count"],
            rate=frozen["scenarios"][key]["accept_rate"] or 0.0,
            ar=frozen["scenarios"][key]["accept_or_review_rate"] or 0.0,
        )
        for key in SCENARIO_KEYS
    )
    sweep_rows = "\n".join(
        "| {wf:.2f} | {wp:.2f} | {a1:.6f} | {a2:.6f} | {r1:.6f} | {r2:.6f} |".format(
            wf=entry["w_face"],
            wp=entry["w_fingerprint"],
            a1=entry["scenarios"][
                "attack_face_genuine_fingerprint_impostor"
            ]["accept_rate"]
            or 0.0,
            a2=entry["scenarios"][
                "attack_face_impostor_fingerprint_genuine"
            ]["accept_rate"]
            or 0.0,
            r1=entry["scenarios"]["reference_genuine_both"]["accept_rate"] or 0.0,
            r2=entry["scenarios"]["reference_impostor_both"]["accept_rate"] or 0.0,
        )
        for entry in report["weight_settings"]
    )
    limitations = "\n".join(
        f"- {limitation}" for limitation in report["limitations"]
    )
    return f"""# Scénario d'attaque mono-modalité — TEST gelé (T21.7)

Mesure expérimentale au niveau des scores, avec les paramètres gelés T21.1
(`fusion.json` version `{report['fusion_version']}`, `thresholds.json` version
`{report['thresholds_version']}`), sans aucun réétalonnage.

## Définitions

- Attaque visage authentique + empreinte imposteur : score visage d'une paire
  genuine croisé avec un score d'empreinte d'une paire imposteur.
- Attaque visage imposteur + empreinte authentique : score visage d'une paire
  imposteur croisé avec un score d'empreinte d'une paire genuine.
- Références : paires TEST genuine/genuine et imposteur/imposteur originales.
- Acceptation : score fusionné `>= t_high` ({report['t_high']!r}).
  Acceptation ou revue : score `>= t_low` ({report['t_low']!r}).

## Effectif

- Échantillons TEST valides : `{report['sample_count']}` ; sujets : `{report['subjects']}`.
- Paires genuines : `{report['genuine_pairs']}` ; paires imposteurs : `{report['impostor_pairs']}`.
- Essais d'attaque par scénario : `{report['attack_trials_per_scenario']}` (produit cartésien des scores disponibles).

## Poids gelés (`w_face={report['frozen_weights']['face']}`, `w_fingerprint={report['frozen_weights']['fingerprint']}`)

| Scénario | Essais | ACCEPT | REVIEW | REJECT | Taux d'acceptation | Taux acceptation+revue |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
{rows}

## Analyse distincte des poids

Seuils gelés conservés sans réétalonnage ; tableau complet dans
`attack_single_modality.csv` et figure `figures/attack_single_modality.png`.

| `w_face` | `w_fingerprint` | Attaque visage authentique | Attaque empreinte authentique | Réf. genuine | Réf. imposteur |
| ---: | ---: | ---: | ---: | ---: | ---: |
{sweep_rows}

## Limites

{limitations}

## Sources

- `eval/results/test/attack_single_modality.json`
- `eval/results/test/attack_single_modality.csv`
- `eval/results/test/figures/attack_single_modality.png`
"""


def _figure(
    path: Path,
    entries: Sequence[dict[str, Any]],
) -> None:
    weights = [entry["w_face"] for entry in entries]
    styles = {
        "attack_face_genuine_fingerprint_impostor": (
            "Attaque visage authentique + empreinte imposteur",
            "#d62728",
            "--",
        ),
        "attack_face_impostor_fingerprint_genuine": (
            "Attaque visage imposteur + empreinte authentique",
            "#ff7f0e",
            "-.",
        ),
        "reference_genuine_both": (
            "Référence genuine (deux modalités)",
            "#2ca02c",
            "-",
        ),
        "reference_impostor_both": (
            "Référence imposteur (deux modalités)",
            "#1f77b4",
            ":",
        ),
    }
    fig, ax = plt.subplots(figsize=(8.0, 4.5))
    for key, (label, colour, line_style) in styles.items():
        rates = [
            (entry["scenarios"][key]["accept_rate"] or 0.0) * 100.0
            for entry in entries
        ]
        ax.plot(weights, rates, color=colour, linestyle=line_style, label=label)
    ax.axvline(0.65, color="#555555", linewidth=1.0, linestyle=":")
    ax.set_xlabel("Poids visage (poids empreinte = 1 - poids visage)")
    ax.set_ylabel("Taux d'acceptation ACCEPT (%)")
    ax.set_ylim(-5.0, 105.0)
    ax.set_xlim(0.0, 1.0)
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=8)
    ax.set_title("Attaques mono-modalité et références par réglage de poids")
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=120, metadata={"Software": None})
    plt.close(fig)


def run_single_modality_analysis(
    *,
    scores_path: Path = DEFAULT_SCORES_PATH,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    figures_dir: Path = DEFAULT_FIGURES_DIR,
    validate_freeze: bool = True,
) -> dict[str, Any]:
    """Produit le rapport agrégé du scénario d'attaque mono-modalité."""
    scores_path = Path(scores_path)
    output_dir = Path(output_dir)
    figures_dir = Path(figures_dir)
    if validate_freeze:
        fusion_config, thresholds = validate_frozen_configs()
    else:
        fusion_config = load_fusion_config(FUSION_CONFIG_PATH)
        thresholds = load_thresholds(THRESHOLDS_CONFIG_PATH)
    scores = load_test_scores(scores_path, validate_freeze=validate_freeze)
    (
        genuine_face,
        impostor_face,
        genuine_fingerprint,
        impostor_fingerprint,
        genuine_pairs,
        impostor_pairs,
    ) = _extract_score_arrays(scores)
    face_normalizer = MinMaxNormalizer.from_dict(
        {"min": fusion_config.face_min, "max": fusion_config.face_max}
    )
    fingerprint_normalizer = MinMaxNormalizer.from_dict(
        {"min": fusion_config.fp_min, "max": fusion_config.fp_max}
    )
    entries = [
        evaluate_weight_setting(
            genuine_face_scores=genuine_face,
            impostor_face_scores=impostor_face,
            genuine_fingerprint_scores=genuine_fingerprint,
            impostor_fingerprint_scores=impostor_fingerprint,
            genuine_pairs=genuine_pairs,
            impostor_pairs=impostor_pairs,
            face_normalizer=face_normalizer,
            fingerprint_normalizer=fingerprint_normalizer,
            thresholds=thresholds,
            face_weight=face_weight,
            fingerprint_weight=fingerprint_weight,
        )
        for face_weight, fingerprint_weight in weight_settings()
    ]
    frozen_entry = next(
        entry
        for entry in entries
        if math.isclose(
            entry["w_face"], fusion_config.weights.face, rel_tol=0.0, abs_tol=1e-9
        )
        and math.isclose(
            entry["w_fingerprint"],
            fusion_config.weights.fingerprint,
            rel_tol=0.0,
            abs_tol=1e-9,
        )
    )
    subjects = {
        subject
        for pair in scores.pairs
        for subject in (pair.subject_a, pair.subject_b)
    }
    report: dict[str, Any] = {
        "split": "test",
        "seed": SEED,
        "frozen": True,
        "fusion_version": fusion_config.version,
        "thresholds_version": thresholds.version,
        "t_low": thresholds.t_low,
        "t_high": thresholds.t_high,
        "delta": thresholds.delta,
        "normalization_bounds": {
            "face": {"min": fusion_config.face_min, "max": fusion_config.face_max},
            "fingerprint": {"min": fusion_config.fp_min, "max": fusion_config.fp_max},
        },
        "frozen_weights": {
            "face": fusion_config.weights.face,
            "fingerprint": fusion_config.weights.fingerprint,
        },
        "sample_count": scores.sample_count,
        "subjects": len(subjects),
        "genuine_pairs": scores.genuine_pairs,
        "impostor_pairs": scores.impostor_pairs,
        "attack_trials_per_scenario": (
            len(genuine_face) * len(impostor_fingerprint)
        ),
        "scenario_definitions": {
            "attack_face_genuine_fingerprint_impostor": (
                "Score visage d'une paire genuine croisé avec un score "
                "d'empreinte d'une paire imposteur."
            ),
            "attack_face_impostor_fingerprint_genuine": (
                "Score visage d'une paire imposteur croisé avec un score "
                "d'empreinte d'une paire genuine."
            ),
            "reference_genuine_both": (
                "Paires TEST genuine/genuine originales (deux modalités "
                "authentiques)."
            ),
            "reference_impostor_both": (
                "Paires TEST imposteur/imposteur originales (deux modalités "
                "imposteurs)."
            ),
        },
        "frozen_weight_summary": frozen_entry,
        "weight_settings": entries,
        "limitations": [
            (
                "Mesure expérimentale au niveau des scores par produit "
                "cartésien : hypothèse d'indépendance entre score visage et "
                "score empreinte, sans nouvelle acquisition d'images."
            ),
            (
                "Ne simule pas une attaque de présentation physique ni le "
                "spoofing : aucun mécanisme de liveness n'est implémenté en V1."
            ),
            (
                "Effectif TEST très faible (4 échantillons valides, 2 sujets, "
                "3 paires genuines, 3 paires imposteurs) : taux observés "
                "grossiers, sans valeur statistique ni intervalle de confiance."
            ),
            (
                "Les seuils figés sont conservés pour tous les réglages de "
                "poids ; l'analyse des poids est illustrative et ne réétalonne "
                "rien. Seul le réglage gelé (0,65 / 0,35) fait foi."
            ),
            (
                "Les normes min-max sont celles du gel T21.1 (bornes DEV) et "
                "aucune modalité n'est absente : le mode fusion est BOTH."
            ),
        ],
    }
    _atomic_write(
        output_dir / "attack_single_modality.json",
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
    )
    csv_buffer = io.StringIO(newline="")
    writer = csv.DictWriter(
        csv_buffer, fieldnames=list(CSV_COLUMNS), lineterminator="\n"
    )
    writer.writeheader()
    for entry in entries:
        row: dict[str, Any] = {
            "w_face": f"{entry['w_face']:.6f}",
            "w_fingerprint": f"{entry['w_fingerprint']:.6f}",
        }
        for key in SCENARIO_KEYS:
            scenario = entry["scenarios"][key]
            row[f"{key}_accept_rate"] = (
                "" if scenario["accept_rate"] is None else f"{scenario['accept_rate']:.6f}"
            )
            row[f"{key}_accept_or_review_rate"] = (
                ""
                if scenario["accept_or_review_rate"] is None
                else f"{scenario['accept_or_review_rate']:.6f}"
            )
        writer.writerow(row)
    _atomic_write(output_dir / "attack_single_modality.csv", csv_buffer.getvalue())
    _atomic_write(
        output_dir / "attack_single_modality.md",
        _markdown(report),
    )
    _figure(figures_dir / "attack_single_modality.png", entries)
    return report


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Scénario d'attaque mono-modalité sur scores TEST gelés (T21.7)."
    )
    parser.add_argument("--scores", type=Path, default=DEFAULT_SCORES_PATH)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--figures-dir", type=Path, default=DEFAULT_FIGURES_DIR)
    args = parser.parse_args()
    report = run_single_modality_analysis(
        scores_path=args.scores,
        output_dir=args.output_dir,
        figures_dir=args.figures_dir,
    )
    frozen = report["frozen_weight_summary"]
    print(f"Rapport écrit : {args.output_dir / 'attack_single_modality.json'}")
    print(
        "Poids gelés : "
        f"w_face={frozen['w_face']:.2f}, w_fingerprint={frozen['w_fingerprint']:.2f}"
    )
    for key in SCENARIO_KEYS:
        scenario = frozen["scenarios"][key]
        rate = scenario["accept_rate"]
        print(f"{key}: accept_rate={rate!r} ({scenario['accept_count']}/{scenario['trials']})")


if __name__ == "__main__":
    main()

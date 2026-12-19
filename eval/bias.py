"""Analyse de sous-groupes à partir des seules métadonnées réelles (T21.6).

Le script ne déduit jamais d'attribut démographique depuis un nom, un chemin
d'image ou un identifiant. Il inventorie les colonnes réellement présentes
dans le manifeste `eval/subjects.csv`, un éventuel fichier explicite
`eval/subject_metadata.csv` (colonnes `subject_id,<dimensions>`), et les
fichiers de métadonnées optionnels LFW/FVC. En l'absence de métadonnées
démographiques réelles, il écrit explicitement que l'analyse est indisponible
et que l'absence de données ne démontre pas l'absence de biais.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import os
import sys
import tempfile
from collections import Counter
from pathlib import Path
from typing import Any

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

try:
    from eval.config import DATA_DIR, SEED
    from eval.freeze_guard import (
        CALIBRATION_METADATA_PATH,
        TEST_RESULTS_DIR,
        validate_frozen_configs,
    )
    from eval.test_evaluation import (
        MODALITY_LABELS,
        TestPair,
        load_test_scores,
        verification_metrics,
    )
except ImportError:  # pragma: no cover - exécution depuis eval/
    from config import DATA_DIR, SEED
    from freeze_guard import (
        CALIBRATION_METADATA_PATH,
        TEST_RESULTS_DIR,
        validate_frozen_configs,
    )
    from test_evaluation import (
        MODALITY_LABELS,
        TestPair,
        load_test_scores,
        verification_metrics,
    )

DEFAULT_MANIFEST_PATH = (
    Path(__file__).resolve().parents[1] / "eval" / "subjects.csv"
)
DEFAULT_METADATA_PATH = (
    Path(__file__).resolve().parents[1] / "eval" / "subject_metadata.csv"
)
DEFAULT_SCORES_PATH = TEST_RESULTS_DIR / "scores_test.csv"
DEFAULT_OUTPUT_DIR = TEST_RESULTS_DIR
DEFAULT_JSON_PATH = DEFAULT_OUTPUT_DIR / "bias.json"
DEFAULT_MARKDOWN_PATH = DEFAULT_OUTPUT_DIR / "bias.md"

BASE_MANIFEST_COLUMNS = (
    "subject_id",
    "split",
    "face_paths",
    "finger_paths",
)
OPTIONAL_LFW_METADATA_FILES = (
    "lfw_attributes.txt",
    "lfw/lfw_attributes.txt",
    "lfw/lfw_funneled/lfw_attributes.txt",
    "lfw-funneled-attributes.txt",
)
OPTIONAL_FVC_METADATA_FILES = (
    "fvc/fvc_metadata.csv",
    "fvc/metadata.csv",
)
METRIC_KEYS = (
    "eer",
    "auc",
    "far_at_t_high",
    "frr_at_t_high",
    "frr_at_far_target",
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


def _metadata_file_present(
    data_dir: Path | None, candidates: tuple[str, ...]
) -> bool:
    if data_dir is None:
        return False
    return any((Path(data_dir) / candidate).is_file() for candidate in candidates)


def _clean_fieldnames(fieldnames: list[str] | None) -> list[str]:
    if not fieldnames:
        return []
    return [str(name).strip() for name in fieldnames if str(name).strip()]


def discover_dimensions(
    manifest_columns: list[str],
    explicit_columns: list[str],
) -> list[str]:
    """Retourne uniquement les colonnes explicites hors champs de base."""
    dimensions: list[str] = []
    for column in [*manifest_columns, *explicit_columns]:
        if column == "subject_id" or column in BASE_MANIFEST_COLUMNS:
            continue
        if column not in dimensions:
            dimensions.append(column)
    return dimensions


def load_manifest_metadata(
    manifest_path: Path,
) -> tuple[list[str], dict[str, dict[str, str]], dict[str, Any]]:
    """Lit le manifeste réel et n'extrait que des colonnes explicitement présentes."""
    manifest_path = Path(manifest_path)
    with manifest_path.open(encoding="utf-8-sig", newline="") as manifest_file:
        reader = csv.DictReader(manifest_file)
        columns = _clean_fieldnames(reader.fieldnames)
        rows = list(reader)

    extra_dimensions = [
        column
        for column in columns
        if column != "subject_id" and column not in BASE_MANIFEST_COLUMNS
    ]
    subject_values: dict[str, dict[str, str]] = {}
    split_counts: Counter[str] = Counter()
    for row in rows:
        subject_id = (row.get("subject_id") or "").strip()
        if not subject_id:
            continue
        split = (row.get("split") or "").strip()
        split_counts[split] += 1
        values: dict[str, str] = {}
        for column in extra_dimensions:
            value = (row.get(column) or "").strip()
            if value:
                values[column] = value
        if values:
            subject_values[subject_id] = values

    inventory = {
        "manifest_columns": columns,
        "manifest_extra_dimensions": extra_dimensions,
        "manifest_subject_count": len(rows),
        "manifest_split_counts": dict(sorted(split_counts.items())),
    }
    return columns, subject_values, inventory


def load_explicit_metadata(path: Path) -> tuple[list[str], dict[str, dict[str, str]]]:
    """Charge un CSV optionnel `subject_id,<dimensions>` fourni explicitement."""
    path = Path(path)
    if not path.is_file():
        return [], {}
    with path.open(encoding="utf-8-sig", newline="") as metadata_file:
        reader = csv.DictReader(metadata_file)
        columns = _clean_fieldnames(reader.fieldnames)
        if "subject_id" not in columns:
            raise ValueError(
                "Le fichier de métadonnées doit contenir une colonne subject_id."
            )
        dimensions = [
            column
            for column in columns
            if column not in BASE_MANIFEST_COLUMNS
        ]
        rows: dict[str, dict[str, str]] = {}
        for row in reader:
            subject_id = (row.get("subject_id") or "").strip()
            if not subject_id:
                continue
            values = {
                dimension: (row.get(dimension) or "").strip()
                for dimension in dimensions
                if (row.get(dimension) or "").strip()
            }
            if values:
                rows[subject_id] = values
    return dimensions, rows


def _empty_metric_set() -> dict[str, float | None]:
    return {key: None for key in METRIC_KEYS}


def analyze_subgroups(
    pairs: tuple[TestPair, ...] | list[TestPair],
    metadata_by_subject: dict[str, dict[str, str]],
    dimensions: list[str],
    *,
    t_high: float,
    far_target: float,
) -> dict[str, Any]:
    """Calcule des métriques par sous-groupe explicite, sans imputation.

    Une paire genuines appartient au sous-groupe de son sujet. Une paire
    imposteur n'est comptée que si les deux sujets partagent la même valeur
    explicite ; les paires inter-groupes sont comptées à part et ne sont pas
    réaffectées arbitrairement.
    """
    results: dict[str, Any] = {}
    pair_subjects = {
        subject
        for pair in pairs
        for subject in (pair.subject_a, pair.subject_b)
    }
    for dimension in dimensions:
        covered_subjects = {
            subject
            for subject, values in metadata_by_subject.items()
            if subject in pair_subjects and dimension in values
        }
        group_scores: dict[str, dict[str, dict[str, list[float]]]] = {}
        group_subjects: dict[str, set[str]] = {}
        group_samples: dict[str, set[tuple[str, str]]] = {}
        missing_pairs = 0
        cross_group_impostors = 0
        for pair in pairs:
            values_a = metadata_by_subject.get(pair.subject_a, {})
            values_b = metadata_by_subject.get(pair.subject_b, {})
            group_a = values_a.get(dimension)
            group_b = values_b.get(dimension)
            if group_a is None or group_b is None:
                missing_pairs += 1
                continue
            if pair.label == "impostor" and group_a != group_b:
                cross_group_impostors += 1
                continue
            if group_a != group_b:
                missing_pairs += 1
                continue
            group = group_scores.setdefault(
                group_a,
                {
                    name: {"genuine": [], "impostor": []}
                    for name in MODALITY_LABELS
                },
            )
            group_subjects.setdefault(group_a, set()).update(
                (pair.subject_a, pair.subject_b)
            )
            group_samples.setdefault(group_a, set()).update(
                (pair.sample_key_a, pair.sample_key_b)
            )
            target = "genuine" if pair.label == "genuine" else "impostor"
            scores_by_modality = {
                "face": pair.face_score,
                "fingerprint": pair.fp_score,
                "fusion": pair.fusion_score,
            }
            for name, score in scores_by_modality.items():
                group[name][target].append(float(score))

        groups: dict[str, Any] = {}
        for group, modalities in sorted(group_scores.items()):
            group_report: dict[str, Any] = {}
            for name in MODALITY_LABELS:
                genuine_scores = modalities[name]["genuine"]
                impostor_scores = modalities[name]["impostor"]
                if genuine_scores and impostor_scores:
                    metrics = verification_metrics(
                        genuine_scores,
                        impostor_scores,
                        t_high=t_high,
                        far_target=far_target,
                    )
                else:
                    metrics = _empty_metric_set()
                group_report[name] = {
                    "genuine_pairs": len(genuine_scores),
                    "impostor_pairs": len(impostor_scores),
                    "available": bool(genuine_scores and impostor_scores),
                    **metrics,
                }
            group_report["subjects"] = len(group_subjects[group])
            group_report["samples"] = len(group_samples[group])
            groups[group] = group_report
        results[dimension] = {
            "covered_subjects": len(covered_subjects),
            "groups": groups,
            "missing_pairs": missing_pairs,
            "cross_group_impostor_pairs_excluded": cross_group_impostors,
            "available": bool(groups),
        }
    return results


def run_bias_analysis(
    *,
    manifest_path: Path = DEFAULT_MANIFEST_PATH,
    metadata_path: Path = DEFAULT_METADATA_PATH,
    scores_path: Path = DEFAULT_SCORES_PATH,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    json_path: Path | None = None,
    markdown_path: Path | None = None,
    validate_freeze: bool = True,
) -> dict[str, Any]:
    """Produit le rapport agrégé de disponibilité et, si réelles, les métriques."""
    manifest_path = Path(manifest_path)
    metadata_path = Path(metadata_path)
    scores_path = Path(scores_path)
    output_dir = Path(output_dir)
    json_path = (
        Path(json_path) if json_path is not None else output_dir / "bias.json"
    )
    markdown_path = (
        Path(markdown_path) if markdown_path is not None else output_dir / "bias.md"
    )
    if validate_freeze:
        _, thresholds = validate_frozen_configs()
    else:
        from app.decision.thresholds import load_thresholds

        thresholds = load_thresholds()
    metadata = json.loads(
        Path(CALIBRATION_METADATA_PATH).read_text(encoding="utf-8")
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

    manifest_columns, manifest_values, inventory = load_manifest_metadata(
        manifest_path
    )
    explicit_columns, explicit_values = (
        load_explicit_metadata(metadata_path)
        if metadata_path.is_file()
        else ([], {})
    )
    dimensions = discover_dimensions(manifest_columns, explicit_columns)

    metadata_by_subject: dict[str, dict[str, str]] = {}
    for source in (manifest_values, explicit_values):
        for subject_id, values in source.items():
            merged = metadata_by_subject.setdefault(subject_id, {})
            merged.update(values)

    scores = load_test_scores(scores_path, validate_freeze=validate_freeze)
    score_subjects = {
        subject
        for pair in scores.pairs
        for subject in (pair.subject_a, pair.subject_b)
    }
    coverage = {
        dimension: len(
            [
                subject
                for subject in score_subjects
                if dimension in metadata_by_subject.get(subject, {})
            ]
        )
        for dimension in dimensions
    }
    usable_dimensions = [
        dimension
        for dimension in dimensions
        if any(
            dimension in metadata_by_subject.get(subject, {})
            for subject in score_subjects
        )
    ]

    if usable_dimensions:
        subgroup_results = analyze_subgroups(
            scores.pairs,
            metadata_by_subject,
            usable_dimensions,
            t_high=thresholds.t_high,
            far_target=far_target,
        )
        subgroups_available = any(
            result["available"] for result in subgroup_results.values()
        )
        reason = (
            "Métadonnées explicites présentes pour au moins un sous-groupe des "
            "sujets TEST valides."
            if subgroups_available
            else "Métadonnées présentes mais effectifs par sous-groupe insuffisants "
            "pour estimer des métriques."
        )
    else:
        subgroup_results = {}
        subgroups_available = False
        reason = (
            "Aucune métadonnée démographique ou de sous-groupe réelle n'est "
            "disponible dans le manifeste ou un fichier explicite ; les noms de "
            "fichiers et chemins ne sont jamais utilisés pour inférer un attribut."
        )

    report: dict[str, Any] = {
        "split": "test",
        "seed": SEED,
        "frozen": True,
        "thresholds_version": thresholds.version,
        "t_high": thresholds.t_high,
        "far_target_effective": far_target,
        "metadata_inventory": {
            **inventory,
            "explicit_metadata_file": metadata_path.name,
            "explicit_metadata_present": metadata_path.is_file(),
            "explicit_metadata_columns": explicit_columns,
            "optional_lfw_metadata_present": _metadata_file_present(
                Path(DATA_DIR) if DATA_DIR is not None else None,
                OPTIONAL_LFW_METADATA_FILES,
            ),
            "optional_fvc_metadata_present": _metadata_file_present(
                Path(DATA_DIR) if DATA_DIR is not None else None,
                OPTIONAL_FVC_METADATA_FILES,
            ),
            "demographic_metadata_available": bool(dimensions),
            "test_samples": scores.sample_count,
            "test_subjects": len(score_subjects),
            "test_genuine_pairs": scores.genuine_pairs,
            "test_impostor_pairs": scores.impostor_pairs,
        },
        "dimensions_detected": dimensions,
        "dimension_subject_coverage": coverage,
        "dimensions_analyzed": usable_dimensions,
        "subgroups_available": subgroups_available,
        "subgroup_results": subgroup_results,
        "reason": reason,
        "absence_of_data_is_not_absence_of_bias": True,
        "conclusion": (
            "Analyse de sous-groupes réalisée uniquement pour les dimensions "
            "explicitement renseignées ; les effectifs restent très faibles et "
            "aucune conclusion d'équité générale n'est tirée."
            if subgroups_available
            else (
                "Aucune analyse de sous-groupes démographiques n'est réalisable "
                "avec les métadonnées réelles disponibles. L'absence de données "
                "ne permet aucune conclusion sur l'absence ou la présence de "
                "biais."
            )
        ),
        "limitations": [
            (
                "Le manifeste réel ne contient que subject_id, split, face_paths "
                "et finger_paths ; aucun âge, sexe, ethnicité, géographie ni "
                "condition d'acquisition n'est renseigné."
            ),
            (
                "Aucun attribut n'est déduit depuis les noms de personnes LFW, "
                "les noms de doigts FVC, les chemins, les identifiants ou les "
                "scores : ce serait une inférence non fondée."
            ),
            (
                "L'absence de métadonnées démographiques réelles n'équivaut pas "
                "à l'absence de biais ; aucune garantie d'équité n'est apportée."
            ),
            (
                "Même avec des métadonnées explicites, l'effectif TEST valide "
                "(4 échantillons, 2 sujets) serait insuffisant pour une "
                "estimation statistique de sous-groupes."
            ),
        ],
    }

    _atomic_write(
        json_path,
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
    )
    detected_lines = (
        ", ".join(f"`{dimension}`" for dimension in dimensions)
        if dimensions
        else "aucune"
    )
    analyzed_lines = (
        ", ".join(f"`{dimension}`" for dimension in usable_dimensions)
        if usable_dimensions
        else "aucune"
    )
    limitation_lines = "\n".join(
        f"- {limitation}" for limitation in report["limitations"]
    )
    markdown = f"""# Analyse de sous-groupes et biais — TEST gelé (T21.6)

Rapport agrégé fondé uniquement sur les métadonnées réellement présentes.

## Inventaire des métadonnées

- Colonnes du manifeste réel : `{', '.join(manifest_columns)}`
- Dimensions supplémentaires du manifeste : {detected_lines}
- Fichier explicite `{metadata_path.name}` présent : `{'oui' if metadata_path.is_file() else 'non'}`
- Métadonnées LFW optionnelles présentes : `{'oui' if report['metadata_inventory']['optional_lfw_metadata_present'] else 'non'}`
- Métadonnées FVC optionnelles présentes : `{'oui' if report['metadata_inventory']['optional_fvc_metadata_present'] else 'non'}`
- Sujets du manifeste : `{inventory['manifest_subject_count']}` (répartition : `{json.dumps(inventory['manifest_split_counts'], ensure_ascii=False)}`)
- Échantillons TEST valides : `{scores.sample_count}` ; sujets TEST valides : `{len(score_subjects)}` ; paires genuines : `{scores.genuine_pairs}` ; paires imposteurs : `{scores.impostor_pairs}`

## Sous-groupes

- Dimensions détectées : {detected_lines}
- Dimensions analysées : {analyzed_lines}
- Analyse de sous-groupes disponible : `{'oui' if subgroups_available else 'non'}`
- Motif : {reason}

**Constat** : {report['conclusion']}

## Limites

{limitation_lines}
"""
    _atomic_write(markdown_path, markdown)
    return report


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Analyse de sous-groupes à partir de métadonnées réelles."
    )
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST_PATH)
    parser.add_argument("--metadata", type=Path, default=DEFAULT_METADATA_PATH)
    parser.add_argument("--scores", type=Path, default=DEFAULT_SCORES_PATH)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    args = parser.parse_args()
    report = run_bias_analysis(
        manifest_path=args.manifest,
        metadata_path=args.metadata,
        scores_path=args.scores,
        output_dir=args.output_dir,
    )
    print(f"JSON écrit : {Path(args.output_dir) / 'bias.json'}")
    print(f"Rapport écrit : {Path(args.output_dir) / 'bias.md'}")
    print(
        f"Métadonnées démographiques disponibles : "
        f"{report['metadata_inventory']['demographic_metadata_available']} ; "
        f"analyse de sous-groupes : {report['subgroups_available']}"
    )


if __name__ == "__main__":
    main()

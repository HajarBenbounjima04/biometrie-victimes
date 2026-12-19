"""Construit le résumé TEST unique et le rapport docs/evaluation.md (T21.8).

Toutes les sorties agrégées TEST (métriques, robustesse, biais, attaque
mono-modalité, cohérence API/latence) sont consolidées dans
`eval/results/summary.json`. `docs/evaluation.md` est ensuite généré depuis ce
résumé lu sur disque : chaque chiffre du rapport provient du JSON, source unique
de vérité.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import Any

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

try:
    from eval.config import PROJECT_ROOT, SEED
    from eval.freeze_guard import (
        CALIBRATION_METADATA_PATH,
        FUSION_CONFIG_PATH,
        TEST_RESULTS_DIR,
        THRESHOLDS_CONFIG_PATH,
        validate_frozen_configs,
    )
except ImportError:  # pragma: no cover - exécution depuis eval/
    from config import PROJECT_ROOT, SEED
    from freeze_guard import (
        CALIBRATION_METADATA_PATH,
        FUSION_CONFIG_PATH,
        TEST_RESULTS_DIR,
        THRESHOLDS_CONFIG_PATH,
        validate_frozen_configs,
    )

DEFAULT_TEST_DIR = TEST_RESULTS_DIR
DEFAULT_SUMMARY_PATH = DEFAULT_TEST_DIR / "summary.json"
DEFAULT_EVALUATION_PATH = PROJECT_ROOT / "docs" / "evaluation.md"

TRACKED_ARTIFACT_RELATIVES = (
    "api_consistency.json",
    "api_consistency.md",
    "attack_single_modality.csv",
    "attack_single_modality.json",
    "attack_single_modality.md",
    "bias.json",
    "bias.md",
    "comparison.csv",
    "comparison.md",
    "env.txt",
    "exclusions_test.json",
    "figures/attack_single_modality.png",
    "figures/comparison_det.png",
    "figures/comparison_roc.png",
    "figures/det_test.png",
    "figures/far_frr_threshold_test.png",
    "figures/robustness_face.png",
    "figures/robustness_fingerprint.png",
    "figures/robustness_fusion.png",
    "figures/roc_test.png",
    "identification_test.json",
    "metrics_test.json",
    "robustness.csv",
    "robustness.json",
    "robustness.md",
    "run_summary.json",
)

REQUIRED_SUMMARY_KEYS = (
    "schema_version",
    "split",
    "seed",
    "protocol",
    "dataset",
    "freeze",
    "exclusions",
    "verification",
    "comparison",
    "identification",
    "robustness",
    "bias",
    "single_modality_attack",
    "api_consistency",
    "limitations",
    "artifacts_sha256",
    "sources",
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


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as input_file:
        for chunk in iter(lambda: input_file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _load_json(path: Path) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def parse_bootstrap_metadata(comparison_markdown: str) -> dict[str, Any]:
    """Lit les métadonnées bootstrap publiées dans comparison.md."""
    match = re.search(
        r"Bootstrap non paramétrique par sujet\s*:\s*`(?P<draws>\d+)` tirages,\s*"
        r"graine\s*`(?P<seed>\d+)`.*?Rééchantillonnage des\s*"
        r"`(?P<subjects>\d+)` sujets.*?Tirages valides\s*:\s*"
        r"`(?P<valid>\d+)`\s*;\s*tirages indéfinis[^:]*:\s*"
        r"`(?P<undefined>\d+)`",
        comparison_markdown,
        flags=re.DOTALL,
    )
    if match is None:
        raise ValueError("Métadonnées bootstrap introuvables dans comparison.md.")
    return {
        "draws": int(match.group("draws")),
        "seed": int(match.group("seed")),
        "subjects_resampled": int(match.group("subjects")),
        "valid_replicates": int(match.group("valid")),
        "undefined_replicates": int(match.group("undefined")),
        "confidence_intervals_reported": False,
    }


def load_comparison_rows(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with Path(path).open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        for raw_row in reader:
            row: dict[str, Any] = {"modality": raw_row.get("modality", "")}
            for key, value in raw_row.items():
                if key == "modality":
                    continue
                stripped = (value or "").strip()
                row[key] = float(stripped) if stripped else None
            rows.append(row)
    if not rows:
        raise ValueError("comparison.csv est vide.")
    return rows


def _collect_artifacts(test_dir: Path) -> dict[str, str]:
    hashes: dict[str, str] = {}
    for relative in TRACKED_ARTIFACT_RELATIVES:
        path = Path(test_dir) / relative
        if not path.is_file():
            raise FileNotFoundError(f"Artefact TEST manquant : {path}")
        hashes[relative] = _sha256(path)
    return hashes


def build_summary(
    *,
    test_dir: Path = DEFAULT_TEST_DIR,
    calibration_metadata_path: Path = CALIBRATION_METADATA_PATH,
    validate_freeze: bool = True,
) -> dict[str, Any]:
    """Agrège les résultats TEST réels sans modifier aucun paramètre figé."""
    test_dir = Path(test_dir)
    if validate_freeze:
        fusion_config, thresholds = validate_frozen_configs()
    else:
        from app.biometrics.fusion import load_fusion_config
        from app.decision.thresholds import load_thresholds

        fusion_config = load_fusion_config(FUSION_CONFIG_PATH)
        thresholds = load_thresholds(THRESHOLDS_CONFIG_PATH)

    run_summary = _load_json(test_dir / "run_summary.json")
    metrics = _load_json(test_dir / "metrics_test.json")
    identification = _load_json(test_dir / "identification_test.json")
    exclusions = _load_json(test_dir / "exclusions_test.json")
    robustness_raw = _load_json(test_dir / "robustness.json")
    bias_raw = _load_json(test_dir / "bias.json")
    attack_raw = _load_json(test_dir / "attack_single_modality.json")
    api_raw = _load_json(test_dir / "api_consistency.json")
    calibration = _load_json(calibration_metadata_path)
    comparison_markdown = (test_dir / "comparison.md").read_text(encoding="utf-8")
    comparison_rows = load_comparison_rows(test_dir / "comparison.csv")
    bootstrap = parse_bootstrap_metadata(comparison_markdown)

    comparison_by_modality = {row["modality"]: row for row in comparison_rows}
    for modality in ("face", "fingerprint", "fusion"):
        if modality not in comparison_by_modality:
            raise ValueError(f"Modalité absente de comparison.csv : {modality}")
    single_modalities = [
        comparison_by_modality["face"],
        comparison_by_modality["fingerprint"],
    ]
    best_single = min(
        single_modalities,
        key=lambda row: (
            row["eer"],
            0 if row["modality"] == "face" else 1,
        ),
    )
    fusion_row = comparison_by_modality["fusion"]
    fusion_difference = (
        None
        if fusion_row["eer"] is None or best_single["eer"] is None
        else float(fusion_row["eer"] - best_single["eer"])
    )

    robust_conditions: list[dict[str, Any]] = []
    for condition in robustness_raw["conditions"]:
        robust_conditions.append(
            {
                "condition_id": condition["condition_id"],
                "degraded_modality": condition["degraded_modality"],
                "degradation": condition["degradation"],
                "level": condition["level"],
                "available": bool(condition["available"]),
                "samples_valid": condition["samples_valid"],
                "genuine_pairs": condition["genuine_pairs"],
                "impostor_pairs": condition["impostor_pairs"],
                "eer_face": condition["eer_face"],
                "eer_fingerprint": condition["eer_fingerprint"],
                "eer_fusion": condition["eer_fusion"],
                "excluded_samples": condition["excluded_samples"],
                "error_counts": json.loads(condition["error_counts"]),
            }
        )
    unavailable_conditions = sum(
        not condition["available"] for condition in robust_conditions
    )
    degradation_conditions = [
        condition
        for condition in robust_conditions
        if condition["condition_id"] != "baseline"
    ]
    unavailable_degradations = sum(
        not condition["available"] for condition in degradation_conditions
    )
    robustness = {
        "seed": robustness_raw["seed"],
        "frozen": robustness_raw["frozen"],
        "test_eligible_samples": robustness_raw["test_eligible_samples"],
        "baseline_templates_extracted": robustness_raw[
            "baseline_templates_extracted"
        ],
        "condition_count": len(robust_conditions),
        "degradation_condition_count": len(degradation_conditions),
        "conditions_with_unavailable_eer": unavailable_conditions,
        "degradation_conditions_with_unavailable_eer": unavailable_degradations,
        "available_condition_count": len(robust_conditions)
        - unavailable_conditions,
        "degradation_parameters": robustness_raw["degradation_parameters"],
        "socofing": robustness_raw["socofing"],
        "conditions": robust_conditions,
        "figures": robustness_raw["figures"],
        "limitations": robustness_raw["limitations"],
    }

    test_excluded = exclusions["excluded_samples"]
    test_eligible = exclusions["eligible_samples"]
    test_total_attempted = test_excluded + test_eligible
    exclusions_by_modality = exclusions["errors_by_modality"]
    fp_low_contrast = exclusions_by_modality.get("fingerprint", {}).get(
        "FP_LOW_CONTRAST", 0
    )

    api_consistency = {
        "split": api_raw["split"],
        "frozen": api_raw["frozen"],
        "frozen_config_sha256": api_raw["frozen_config_sha256"],
        "environment": api_raw["environment"],
        "checks": api_raw["checks"],
        "probes": {
            key: value
            for key, value in api_raw["probes"].items()
            if key != "details"
        },
        "offline_consistency": api_raw["offline_consistency"],
        "single_modality": api_raw["single_modality"],
        "leak_checks": api_raw["leak_checks"],
        "latency": api_raw["latency"],
        "limitations": api_raw["limitations"],
    }

    review_band_width = thresholds.t_high - thresholds.t_low
    review_band_ulps = review_band_width / math.ulp(thresholds.t_high)
    latency = api_consistency["latency"]
    bimodal = latency["informational_bimodal"]

    freeze = {
        "fusion": {
            "version": fusion_config.version,
            "provisional": fusion_config.provisional,
            "weights": {
                "face": fusion_config.weights.face,
                "fingerprint": fusion_config.weights.fingerprint,
            },
            "bounds": {
                "face_min": fusion_config.face_min,
                "face_max": fusion_config.face_max,
                "fp_min": fusion_config.fp_min,
                "fp_max": fusion_config.fp_max,
            },
            "sha256": _sha256(FUSION_CONFIG_PATH),
        },
        "thresholds": {
            "version": thresholds.version,
            "provisional": thresholds.provisional,
            "t_low": thresholds.t_low,
            "t_high": thresholds.t_high,
            "delta": thresholds.delta,
            "single_modality_bump": thresholds.single_modality_bump,
            "sha256": _sha256(THRESHOLDS_CONFIG_PATH),
        },
        "calibration_metadata": calibration,
        "review_band": {
            "width": review_band_width,
            "ulp_at_t_high": math.ulp(thresholds.t_high),
            "width_in_ulps": review_band_ulps,
            "effectively_empty": review_band_ulps <= 1.0 + 1e-9,
        },
    }

    dataset = {
        "face_source": "LFW (lfw_funneled)",
        "fingerprint_source": "FVC 2000/2002/2004 Set B",
        "socofing": robustness_raw["socofing"],
        "manifest_subject_count": bias_raw["metadata_inventory"][
            "manifest_subject_count"
        ],
        "manifest_split_counts": bias_raw["metadata_inventory"][
            "manifest_split_counts"
        ],
        "test_samples_total_including_excluded": test_total_attempted,
        "test_eligible_samples": test_eligible,
        "test_excluded_samples": test_excluded,
        "test_exclusions_by_modality": exclusions_by_modality,
        "fingerprint_low_contrast_exclusions": fp_low_contrast,
        "test_valid_samples": metrics["sample_count"],
        "test_valid_subjects": identification["subject_count"],
        "test_genuine_pairs": metrics["genuine_pairs"],
        "test_impostor_pairs": metrics["impostor_pairs"],
    }

    limitations = [
        (
            "Sujets chimériques : chaque sujet associe un visage LFW et un doigt "
            "FVC provenant d'individus différents ; l'indépendance artificielle "
            "entre modalités peut surestimer le gain de la fusion par rapport à "
            "des acquisitions réelles corrélées."
        ),
        (
            "Surestimation possible du gain de fusion : même avec cette "
            "hypothèse d'indépendance favorable, la différence d'EER entre la "
            f"fusion et la meilleure modalité seule est de {fusion_difference} "
            "sur TEST ; le faible effectif ne permet pas de conclure à un gain."
        ),
        (
            "SOCOFing et altérations synthétiques : SOCOFing est absent "
            f"localement (entries_detected={robustness['socofing']['entries_detected']}) ; "
            "les dégradations de robustesse sont simulées en mémoire sur des "
            "images publiques LFW/FVC non dégradées, pas issues d'acquisitions "
            "altérées réelles."
        ),
        (
            f"Faible effectif : {metrics['sample_count']} échantillons TEST "
            f"valides ({identification['subject_count']} sujets, "
            f"{metrics['genuine_pairs']} paires genuines, "
            f"{metrics['impostor_pairs']} paires imposteurs) sur "
            f"{test_total_attempted} échantillons TEST tentés "
            f"({test_excluded} exclus) ; chaque erreur vaut 1/N et les chiffres "
            "sont descriptifs."
        ),
        (
            "Acquisition éloignée et catastrophe : les exclusions qualité sont "
            f"massives ({test_excluded} échantillons exclus sur "
            f"{test_total_attempted}, dont {fp_low_contrast} empreintes à faible "
            f"contraste) et l'échantillon valide s'effondre à {test_eligible} ; "
            "les images LFW/FVC de laboratoire ne représentent pas des "
            "conditions réelles de catastrophe."
        ),
        (
            "Absence de liveness : aucun mécanisme de détection de présentation "
            "ou de spoofing n'est implémenté en V1 ; le scénario T21.7 est une "
            "simulation au niveau des scores, pas une mesure de résistance au "
            "spoofing physique."
        ),
        (
            "Limites des mesures API synthétiques : cohérence API/hors ligne "
            f"limitée à {metrics['sample_count']} échantillons TEST valides "
            f"({identification['subject_count']} sujets) ; latence mesurée en "
            "processus via TestClient, sans réseau, TLS, proxy ni défi "
            f"cryptographique réel ; {latency['synthetic_reference_count']} "
            f"références synthétiques dupliquées explicitement non biométriques "
            f"({latency['total_active_reference_count']} références actives, "
            f"graine {latency['synthetic_seed']}) ; sonde de latence mono-modale "
            f"visage, profil bimodal informatif {bimodal['verify_seconds']} s "
            f"(`/verify`) et {bimodal['identify_seconds']} s (`/identify`) hors "
            "cible sur ce poste."
        ),
        (
            f"Zone REVIEW quasi inexistante : t_low = {thresholds.t_low!r} et "
            f"t_high = {thresholds.t_high!r} sont distants d'une ULP "
            f"({review_band_width!r}, soit {review_band_ulps:.3f} ULP) ; la zone "
            "REVIEW est pratiquement vide."
        ),
        (
            "Biais : aucune métadonnée démographique réelle n'est disponible ; "
            "l'absence de données n'équivaut pas à l'absence de biais et aucune "
            "conclusion d'équité n'est possible. Même avec des métadonnées "
            f"explicites, l'effectif TEST valide ({metrics['sample_count']} "
            f"échantillons, {identification['subject_count']} sujets) serait "
            "insuffisant."
        ),
        (
            "Identification 1:N indisponible sur TEST : effectif insuffisant "
            "(chaque sujet doit disposer d'au moins deux échantillons valides et "
            "contigus) ; aucun CMC, FNIR ou FPIR TEST n'est produit."
        ),
        (
            "Intervalles de confiance non rapportés : le bootstrap par sujet "
            f"retient {bootstrap['valid_replicates']} tirages valides sur "
            f"{bootstrap['draws']} ({bootstrap['undefined_replicates']} "
            "indéfinis) et aucun intervalle n'est estimé ; les métriques restent "
            "descriptives."
        ),
        (
            "Paramètres calibrés sur DEV uniquement "
            f"({calibration['dev_size']} paires : "
            f"{calibration['genuine_pairs']} genuines, "
            f"{calibration['impostor_pairs']} imposteurs), cibles FAR/FRR "
            "effectives adaptées aux résolutions empiriques, marge delta "
            "provisoire, low_sample_size et production_ready à false ; aucun "
            "réglage sur TEST."
        ),
    ]

    summary: dict[str, Any] = {
        "schema_version": 1,
        "split": "test",
        "seed": SEED,
        "protocol": {
            "frozen": True,
            "dev_only_calibration": True,
            "test_tuning_forbidden": True,
            "score_tolerance_for_api": 1e-05,
            "manifest_source": "eval/subjects.csv (local, non versionné)",
            "run_stages": run_summary["stages"],
            "frozen_config_sha256": run_summary["config_sha256"],
            "scores_test_sha256_recorded": run_summary["csv_sha256"].get(
                "scores_test.csv"
            ),
        },
        "dataset": dataset,
        "freeze": freeze,
        "exclusions": exclusions,
        "verification": {
            "metrics": metrics["modalities"],
            "sample_count": metrics["sample_count"],
            "genuine_pairs": metrics["genuine_pairs"],
            "impostor_pairs": metrics["impostor_pairs"],
            "t_high": metrics["t_high"],
            "far_target_effective": metrics["far_target_effective"],
            "thresholds_version": metrics["thresholds_version"],
            "thresholds_provisional": metrics["thresholds_provisional"],
            "frozen": metrics["frozen"],
        },
        "comparison": {
            "rows": comparison_rows,
            "by_modality": comparison_by_modality,
            "best_single_modality": best_single["modality"],
            "best_single_eer": best_single["eer"],
            "fusion_eer_difference_vs_best_single": fusion_difference,
            "eer_gain_vs_face": fusion_row.get("eer_gain_vs_face"),
            "eer_gain_vs_fingerprint": fusion_row.get(
                "eer_gain_vs_fingerprint"
            ),
            "eer_gain_vs_best_single": fusion_row.get(
                "eer_gain_vs_best_single"
            ),
            "bootstrap": bootstrap,
            "figures": {
                "roc": "figures/comparison_roc.png",
                "det": "figures/comparison_det.png",
            },
        },
        "identification": identification,
        "robustness": robustness,
        "bias": bias_raw,
        "single_modality_attack": attack_raw,
        "api_consistency": api_consistency,
        "limitations": limitations,
        "artifacts_sha256": _collect_artifacts(test_dir),
        "sources": {
            "summary": "eval/results/test/summary.json",
            "metrics": "eval/results/test/metrics_test.json",
            "comparison": "eval/results/test/comparison.csv",
            "identification": "eval/results/test/identification_test.json",
            "robustness": "eval/results/test/robustness.json",
            "bias": "eval/results/test/bias.json",
            "attack": "eval/results/test/attack_single_modality.json",
            "api": "eval/results/test/api_consistency.json",
            "calibration": "eval/results/threshold_calibration.json",
        },
    }
    return summary


def _fmt(value: float | None, digits: int = 6) -> str:
    if value is None:
        return "N/A"
    return f"{value:.{digits}f}"


def _modality_table(summary: dict[str, Any]) -> str:
    labels = {"face": "Visage", "fingerprint": "Empreinte", "fusion": "Fusion"}
    lines = [
        "| Modalité | EER | AUC | FAR à `t_high` | FRR à `t_high` | FRR à FAR cible |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for modality in ("face", "fingerprint", "fusion"):
        row = summary["verification"]["metrics"][modality]
        lines.append(
            f"| {labels[modality]} | {_fmt(row['eer'])} | {_fmt(row['auc'])} | "
            f"{_fmt(row['far_at_t_high'])} | {_fmt(row['frr_at_t_high'])} | "
            f"{_fmt(row['frr_at_far_target'])} |"
        )
    return "\n".join(lines)


def _robustness_table(summary: dict[str, Any]) -> str:
    lines = [
        "| Condition | Échantillons valides | Paires G/I | EER visage | EER empreinte | EER fusion |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for condition in summary["robustness"]["conditions"]:
        lines.append(
            f"| `{condition['condition_id']}` | {condition['samples_valid']} | "
            f"{condition['genuine_pairs']} / {condition['impostor_pairs']} | "
            f"{_fmt(condition['eer_face'])} | {_fmt(condition['eer_fingerprint'])} | "
            f"{_fmt(condition['eer_fusion'])} |"
        )
    return "\n".join(lines)


def _attack_frozen_table(summary: dict[str, Any]) -> str:
    labels = {
        "attack_face_genuine_fingerprint_impostor": (
            "Attaque : visage authentique + empreinte imposteur"
        ),
        "attack_face_impostor_fingerprint_genuine": (
            "Attaque : visage imposteur + empreinte authentique"
        ),
        "reference_genuine_both": "Référence : deux modalités authentiques",
        "reference_impostor_both": "Référence : deux modalités imposteur",
    }
    frozen = summary["single_modality_attack"]["frozen_weight_summary"]
    lines = [
        "| Scénario | Essais | ACCEPT | REVIEW | REJECT | Taux d'acceptation | Taux acceptation + revue |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for key, label in labels.items():
        scenario = frozen["scenarios"][key]
        lines.append(
            f"| {label} | {scenario['trials']} | {scenario['accept_count']} | "
            f"{scenario['review_count']} | {scenario['reject_count']} | "
            f"{_fmt(scenario['accept_rate'])} | "
            f"{_fmt(scenario['accept_or_review_rate'])} |"
        )
    return "\n".join(lines)


def _attack_weight_table(summary: dict[str, Any]) -> str:
    lines = [
        "| `w_face` | `w_fingerprint` | Attaque visage authentique | Attaque empreinte authentique | Réf. genuine | Réf. imposteur |",
        "| ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for entry in summary["single_modality_attack"]["weight_settings"]:
        scenarios = entry["scenarios"]
        lines.append(
            f"| {entry['w_face']:.2f} | {entry['w_fingerprint']:.2f} | "
            f"{_fmt(scenarios['attack_face_genuine_fingerprint_impostor']['accept_rate'])} | "
            f"{_fmt(scenarios['attack_face_impostor_fingerprint_genuine']['accept_rate'])} | "
            f"{_fmt(scenarios['reference_genuine_both']['accept_rate'])} | "
            f"{_fmt(scenarios['reference_impostor_both']['accept_rate'])} |"
        )
    return "\n".join(lines)


def render_evaluation_markdown(summary: dict[str, Any]) -> str:
    """Génère docs/evaluation.md exclusivement depuis le résumé JSON."""
    dataset = summary["dataset"]
    freeze = summary["freeze"]
    thresholds = freeze["thresholds"]
    calibration = freeze["calibration_metadata"]
    fusion = freeze["fusion"]
    verification = summary["verification"]
    comparison = summary["comparison"]
    bootstrap = comparison["bootstrap"]
    identification = summary["identification"]
    robustness = summary["robustness"]
    bias = summary["bias"]
    attack = summary["single_modality_attack"]
    api = summary["api_consistency"]
    latency = api["latency"]
    offline = api["offline_consistency"]
    probes = api["probes"]
    single_modality = api["single_modality"]
    leak_checks = api["leak_checks"]
    frozen_attack = attack["frozen_weight_summary"]
    exclusions = dataset["test_exclusions_by_modality"]
    face_errors = exclusions.get("face", {})
    fp_errors = exclusions.get("fingerprint", {})
    limitations_markdown = "\n".join(
        f"- {limitation}" for limitation in summary["limitations"]
    )
    bimodal = latency["informational_bimodal"]
    verify_latency = latency["verify_1to1"]
    identify_latency = latency["identify_1toN"]
    best = summary["comparison"]["best_single_modality"]
    best_label = {"face": "Visage", "fingerprint": "Empreinte"}.get(best, best)
    return f"""# Évaluation finale biométrique — rapport (T21)

> **Source unique de vérité :** tous les chiffres de ce document sont générés
> depuis [`eval/results/summary.json`](../eval/results/summary.json), lui-même
> agrégé à partir des artefacts TEST figés listés dans ce JSON. Ce rapport ne
> contient aucune donnée biométrique brute, identité, image, gabarit ni chemin
> d'image.

## 1. Protocole et jeux de données

- **Split évalué :** `{summary['split']}`, exécuté avec les paramètres gelés
  T21.1 (`frozen: {str(summary['protocol']['frozen']).lower()}`), graine
  `{summary['seed']}`. Aucun réglage, aucune calibration et aucune
  normalisation n'ont été effectués après le gel ; seules les sorties du
  pipeline TEST figé sont agrégées ici.
- **Sources :** visage `{dataset['face_source']}` et empreinte
  `{dataset['fingerprint_source']}` ; SOCOFing disponible :
  `{str(dataset['socofing']['available']).lower()}`.
- **Manifeste local :** `{dataset['manifest_subject_count']}` sujets au total,
  répartition `dev={dataset['manifest_split_counts'].get('dev', 0)}` et
  `test={dataset['manifest_split_counts'].get('test', 0)}`. Le manifeste réel
  reste local et ignoré par Git.
- **Effectif TEST :** `{dataset['test_samples_total_including_excluded']}`
  échantillons TEST tentés ; `{dataset['test_excluded_samples']}` exclus par le
  contrôle qualité de base et `{dataset['test_eligible_samples']}` éligibles.
  L'échantillon valide final comporte `{dataset['test_valid_samples']}`
  échantillons, `{dataset['test_valid_subjects']}` sujets,
  `{dataset['test_genuine_pairs']}` paires genuines et
  `{dataset['test_impostor_pairs']}` paires imposteurs.
- **Exclusions TEST par modalité :** visage
  `{json.dumps(face_errors, ensure_ascii=False, sort_keys=True)}` ; empreinte
  `{json.dumps(fp_errors, ensure_ascii=False, sort_keys=True)}`.
- **Fusion figée :** poids `visage={fusion['weights']['face']}` et
  `empreinte={fusion['weights']['fingerprint']}`, bornes min-max
  `visage=[{fusion['bounds']['face_min']}, {fusion['bounds']['face_max']}]`,
  `empreinte=[{fusion['bounds']['fp_min']}, {fusion['bounds']['fp_max']}]`,
  version `{fusion['version']}`, SHA-256 `{fusion['sha256']}`.
- **Seuils figés :** version `{thresholds['version']}`, `t_low={thresholds['t_low']!r}`,
  `t_high={thresholds['t_high']!r}`, `delta={thresholds['delta']}`,
  `single_modality_bump={thresholds['single_modality_bump']}`, SHA-256
  `{thresholds['sha256']}`.
- **Reproductibilité :** les empreintes SHA-256 de tous les artefacts agrégés
  sont consignées dans `artifacts_sha256` de `summary.json` et les étapes TEST
  exécutées sont `{', '.join(summary['protocol']['run_stages'])}`.

## 2. Limites des données

Ces limites sont obligatoires et s'appliquent à tous les résultats ci-dessous.

{limitations_markdown}

## 3. Résultats FAR, FRR, EER et CMC

### Vérification 1:1 sur TEST figé

Seuil de décision gelé : `t_high={verification['t_high']!r}` ; cible FAR
effective issue de la calibration DEV :
`{verification['far_target_effective']!r}`. Effectif : `{verification['sample_count']}`
échantillons, `{verification['genuine_pairs']}` paires genuines,
`{verification['impostor_pairs']}` paires imposteurs.

{_modality_table(summary)}

Ces valeurs sont purement descriptives : avec `{verification['genuine_pairs']}`
paires genuines et `{verification['impostor_pairs']}` paires imposteurs, une
seule erreur modifie fortement chaque taux.

### Intervalles de confiance

Bootstrap non paramétrique par sujet : `{bootstrap['draws']}` tirages, graine
`{bootstrap['seed']}`, `{bootstrap['subjects_resampled']}` sujets
rééchantillonnés. Tirages valides : `{bootstrap['valid_replicates']}` ;
tirages indéfinis : `{bootstrap['undefined_replicates']}`. Aucun intervalle de
confiance n'est rapporté (`confidence_intervals_reported:
{str(bootstrap['confidence_intervals_reported']).lower()}`) ; les colonnes
d'intervalle de `comparison.csv` restent vides.

### Identification 1:N

Disponibilité : `{str(identification['available']).lower()}`. Motif :
*{identification['reason']}* Aucune métrique CMC, FNIR ou FPIR TEST n'est donc
publiée ; le nombre d'échantillons et de sujets est respectivement
`{identification['sample_count']}` et `{identification['subject_count']}`.

Figures : `figures/roc_test.png`, `figures/det_test.png`,
`figures/comparison_roc.png`, `figures/comparison_det.png`,
`figures/far_frr_threshold_test.png`.

## 4. Fusion versus modalités

- Meilleure modalité seule sur TEST : **{best_label}** avec
  EER `{_fmt(comparison['best_single_eer'])}`.
- EER de la fusion : `{_fmt(comparison['by_modality']['fusion']['eer'])}`.
- Différence absolue d'EER fusion vs meilleure modalité seule :
  `{_fmt(comparison['fusion_eer_difference_vs_best_single'])}`.
- Réduction relative de l'EER vs visage :
  `{_fmt(comparison['eer_gain_vs_face'])}` ; vs empreinte :
  `{_fmt(comparison['eer_gain_vs_fingerprint'])}` ; vs meilleure modalité seule :
  `{_fmt(comparison['eer_gain_vs_best_single'])}`.

**Constat tel quel :** sur cet échantillon TEST, la fusion ne réduit pas
l'EER par rapport à la meilleure modalité seule
(différence `{_fmt(comparison['fusion_eer_difference_vs_best_single'])}`). Ce
résultat ne démontre pas une absence générale de gain : il reflète aussi le
plancher EER de la modalité visage, la résolution grossière due au très faible
effectif, la calibration DEV des poids et le caractère chimérique des sujets
(qui peut au contraire surestimer un gain).

## 5. Robustesse

- Conditions évaluées : `{robustness['condition_count']}` au total, dont
  `{robustness['degradation_condition_count']}` conditions dégradées et la
  ligne de base.
- Conditions dont l'EER est indisponible (`N/A`) :
  `{robustness['conditions_with_unavailable_eer']}` au total, dont
  `{robustness['degradation_conditions_with_unavailable_eer']}` parmi les
  conditions dégradées ; `{robustness['available_condition_count']}` conditions
  disposent de paires genuines et impostaires suffisantes.
- Dégradations appliquées en mémoire, sans écriture disque et sans modifier les
  images ni les paramètres figés : paramètres complets dans
  `summary.json` (`robustness.degradation_parameters`).
- SOCOFing : disponible `{str(robustness['socofing']['available']).lower()}`,
  évalué `{str(robustness['socofing']['evaluated']).lower()}` ; aucune
  altération SOCOFing n'est mesurée.

{_robustness_table(summary)}

Figures : `figures/robustness_face.png`,
`figures/robustness_fingerprint.png`, `figures/robustness_fusion.png`. Les
conditions `N/A` ne sont jamais remplacées par une valeur arbitraire ; avec
`{robustness['test_eligible_samples']}` échantillons de base, ces résultats
sont purement descriptifs.

## 6. Biais par sous-groupes

- Inventaire des métadonnées réelles : colonnes du manifeste
  `{', '.join(bias['metadata_inventory']['manifest_columns'])}` ; dimensions
  supplémentaires `{', '.join(bias['metadata_inventory']['manifest_extra_dimensions']) or 'aucune'}` ;
  fichier explicite `{bias['metadata_inventory']['explicit_metadata_file']}`
  présent : `{str(bias['metadata_inventory']['explicit_metadata_present']).lower()}` ;
  métadonnées LFW optionnelles présentes :
  `{str(bias['metadata_inventory']['optional_lfw_metadata_present']).lower()}` ;
  métadonnées FVC optionnelles présentes :
  `{str(bias['metadata_inventory']['optional_fvc_metadata_present']).lower()}`.
- Dimensions détectées : `{len(bias['dimensions_detected'])}` ; dimensions
  analysées : `{len(bias['dimensions_analyzed'])}`.
- Analyse de sous-groupes disponible :
  `{str(bias['subgroups_available']).lower()}`. Motif : *{bias['reason']}*
- Constat : *{bias['conclusion']}* L'absence de données démographiques
  n'équivaut pas à l'absence de biais ; aucune garantie d'équité n'est
  revendiquée. Même avec des métadonnées explicites, l'effectif TEST valide
  (`{dataset['test_valid_samples']}` échantillons, `{dataset['test_valid_subjects']}`
  sujets) serait statistiquement insuffisant.

## 7. Attaque mono-modalité

- Effectif : `{attack['sample_count']}` échantillons TEST valides,
  `{attack['subjects']}` sujets, `{attack['genuine_pairs']}` paires genuines,
  `{attack['impostor_pairs']}` paires imposteurs ; `{attack['attack_trials_per_scenario']}`
  essais par scénario d'attaque (produit cartésien des scores disponibles).
- Au réglage gelé (`w_face={attack['frozen_weights']['face']}`,
  `w_fingerprint={attack['frozen_weights']['fingerprint']}`) :

{_attack_frozen_table(summary)}

- Analyse distincte des poids (`{len(attack['weight_settings'])}` réglages de
  `{attack['weight_settings'][0]['w_face']}` à
  `{attack['weight_settings'][-1]['w_face']}`, pas de
  `{attack['weight_settings'][1]['w_face'] - attack['weight_settings'][0]['w_face']:g}`,
  seuils gelés conservés sans réétalonnage ; voir
  `attack_single_modality.csv` et
  `figures/attack_single_modality.png`) :

{_attack_weight_table(summary)}

**Interprétation prudente :** au réglage gelé, les deux scénarios d'attaque
mono-modalité ont un taux d'acceptation de
`{_fmt(frozen_attack['scenarios']['attack_face_genuine_fingerprint_impostor']['accept_rate'])}`
(visage authentique) et
`{_fmt(frozen_attack['scenarios']['attack_face_impostor_fingerprint_genuine']['accept_rate'])}`
(empreinte authentique), contre
`{_fmt(frozen_attack['scenarios']['reference_genuine_both']['accept_rate'])}`
pour la référence genuine et
`{_fmt(frozen_attack['scenarios']['reference_impostor_both']['accept_rate'])}`
pour la référence imposteur. Il s'agit d'une mesure expérimentale au niveau des
scores, avec hypothèse d'indépendance entre modalités ; elle **ne mesure ni le
spoofing, ni une attaque de présentation physique**, car le liveness n'est pas
implémenté en V1. Les réglages de poids autres que le gel sont illustratifs et
ne font pas foi.

## 8. Discussion des seuils, cohérence API et latence

### Paramètres et calibration

- Seuils gelés : `t_low={thresholds['t_low']!r}`, `t_high={thresholds['t_high']!r}`,
  `delta={thresholds['delta']}`, `single_modality_bump={thresholds['single_modality_bump']}`,
  `provisional={str(thresholds['provisional']).lower()}` (SHA-256
  `{thresholds['sha256']}`).
- Calibration DEV : `{calibration['dev_size']}` paires
  (`{calibration['genuine_pairs']}` genuines, `{calibration['impostor_pairs']}`
  imposteurs). Cibles demandées :
  FAR `{calibration['far_target_requested']}` et FRR
  `{calibration['frr_target_requested']}` ; cibles effectives après résolution :
  FAR `{calibration['far_target_effective']!r}` et FRR
  `{calibration['frr_target_effective']!r}`.
- Indicateurs de prudence : `delta_provisional={str(calibration.get('delta_provisional')).lower()}`,
  `low_sample_size={str(calibration.get('low_sample_size')).lower()}`,
  `production_ready={str(calibration.get('production_ready')).lower()}`.
- Zone REVIEW : largeur
  `{freeze['review_band']['width']!r}` (soit
  `{freeze['review_band']['width_in_ulps']:.3f}` ULP à `t_high`), donc
  quasi inexistante (`effectively_empty={str(freeze['review_band']['effectively_empty']).lower()}`).
  En pratique, un score est accepté à partir de `t_high`, rejeté en dessous de
  `t_low`, et la zone intermédiaire est réduite à une ULP ; le bump
  mono-modal de `{thresholds['single_modality_bump']}` augmente le seuil haut
  lorsque `mode != BOTH`.

### Validation API, absence de fuite et cohérence hors ligne (T21.5)

- Sondes exécutées : `{probes['total']}` au total (`/verify` :
  `{probes['verify']}`, `/identify` : `{probes['identify']}`), dont
  `{probes['successful']}` réponses `200` et
  `{probes['acquisition_error_count']}` erreurs d'acquisition
  (`{json.dumps(probes['acquisition_error_codes'], ensure_ascii=False, sort_keys=True)}`).
- Réponses en échec ayant créé une décision :
  `{str(probes['failed_requests_created_no_decision']).lower()}` ; messages
  génériques mappés : `{probes['acquisition_message_mismatches']}` écart(s).
- Cohérence API/hors ligne : `{offline['consistent_requests']}/{offline['compared_requests']}`
  requêtes cohérentes, écart absolu maximal sur les scores
  `{offline['max_abs_score_delta']}` (tolérance `{offline['score_tolerance']}`) ;
  recoupement de `scores_test.csv` : `{offline['scores_test_unique_pairs_cross_checked']}`
  paires uniques sur `{offline['scores_test_pairs_available']}` disponibles,
  `{offline['scores_test_cross_check_mismatches']}` écart, écart maximal
  `{offline['scores_test_max_abs_delta']}` ; mono-modalité :
  `{single_modality['checked_requests']}` requêtes vérifiées,
  `{single_modality['mismatches']}` écart.
- Absence de fuite : `{leak_checks['responses_scanned']}` réponses scannées,
  `{leak_checks['forbidden_literals_checked']}` littéraux interdits testés,
  `{len(leak_checks['violations'])}` violation(s) ; clés, chemins, gabarits et
  jetons longs contrôlés.
- Latence (`TestClient` ASGI en processus, serveur préchauffé, `ENV=test` avec
  `challenge_stub` ; hors réseau, TLS et défi crypto réel) :
  - `/verify` 1:1, `{verify_latency['runs']}` mesures : médiane
    `{verify_latency['median_seconds']}` s, p95 `{verify_latency['p95_seconds']}` s,
    max `{verify_latency['max_seconds']}` s, limite `< {verify_latency['limit_seconds']}` s
    (`passed={str(verify_latency['passed']).lower()}`) ;
  - `/identify` 1:N, `{identify_latency['runs']}` mesures contre
    `{latency['total_active_reference_count']}` références actives dont
    `{latency['synthetic_reference_count']}` synthétiques dupliquées non
    biométriques (graine `{latency['synthetic_seed']}`) : médiane
    `{identify_latency['median_seconds']}` s, p95 `{identify_latency['p95_seconds']}` s,
    max `{identify_latency['max_seconds']}` s, limite `< {identify_latency['limit_seconds']}` s
    (`passed={str(identify_latency['passed']).lower()}`) ;
  - sonde de latence mono-modale visage (`{latency['latency_probe_modalities']}`) ;
    profil bimodal informatif hors cible : `/verify`
    `{bimodal['verify_seconds']}` s et `/identify`
    `{bimodal['identify_seconds']}` s.
- Les contrôles T21.5 sont tous validés (`all_checks_passed:
  {str(all(api['checks'].values())).lower()}`) ; la portée et les limites de
  ces mesures synthétiques sont détaillées en section 2.

## 9. Conclusions prudentes

- **Prototype académique uniquement :** aucune aptitude au déploiement
  opérationnel, aucune conformité réglementaire et aucune donnée de victime
  réelle ne sont revendiquées.
- **Vérification 1:1 :** sur `{verification['sample_count']}` échantillons TEST
  valides (`{verification['genuine_pairs']}` paires genuines,
  `{verification['impostor_pairs']}` paires imposteurs), l'EER est de
  `{_fmt(verification['metrics']['face']['eer'])}` pour le visage,
  `{_fmt(verification['metrics']['fingerprint']['eer'])}` pour l'empreinte et
  `{_fmt(verification['metrics']['fusion']['eer'])}` pour la fusion ; ces
  chiffres sont descriptifs et sans intervalle de confiance.
- **Fusion :** aucun gain d'EER n'est démontré face à la meilleure modalité
  seule (différence
  `{_fmt(comparison['fusion_eer_difference_vs_best_single'])}`), et les sujets
  chimériques pourraient au contraire surestimer un gain futur.
- **Identification 1:N :** indisponible sur TEST
  (`available={str(identification['available']).lower()}`) ; aucun CMC/FNIR/FPIR
  n'est affirmé.
- **Robustesse :** `{robustness['conditions_with_unavailable_eer']}` conditions
  sur `{robustness['condition_count']}` n'ont pas d'EER estimable ; les
  résultats restants sont descriptifs et les dégradations sont synthétiques.
- **Biais :** aucune analyse de sous-groupes n'est possible faute de
  métadonnées réelles ; l'absence de données ne prouve pas l'absence de biais.
- **Attaque mono-modalité :** au réglage gelé, les attaques simulées ne sont
  acceptées dans aucun essai
  (`{frozen_attack['scenarios']['attack_face_genuine_fingerprint_impostor']['accept_count']}/{frozen_attack['scenarios']['attack_face_genuine_fingerprint_impostor']['trials']}`
  et
  `{frozen_attack['scenarios']['attack_face_impostor_fingerprint_genuine']['accept_count']}/{frozen_attack['scenarios']['attack_face_impostor_fingerprint_genuine']['trials']}`),
  mais cela ne préjuge ni du spoofing physique ni du liveness, inexistants en
  V1.
- **API et latence :** cohérence API/hors ligne
  `{offline['consistent_requests']}/{offline['compared_requests']}`, aucune
  fuite détectée, latences 1:1 et 1:N sous les cibles sur sonde mono-modale
  visage, mais profil bimodal informatif au-delà des cibles sur ce poste.
- **Seuils :** calibrés sur DEV uniquement, cibles effectives grossières, marge
  `delta` provisoire et zone REVIEW quasi inexistante ; ils ne sont pas prêts
  pour la production.

## 10. Perspectives V2

- **Données plus représentatives et plus nombreuses :** augmenter l'effectif
  TEST, éviter les sujets chimériques ou quantifier l'écart avec des
  acquisitions réelles corrélées, et collecter des conditions dégradées
  réalistes (acquisition éloignée, catastrophe) avec validation éthique et
  juridique.
- **Identification 1:N :** constituer un jeu TEST permettant CMC, FNIR et FPIR
  avec un nombre d'échantillons par sujet suffisant.
- **Liveness et sécurité :** implémenter et évaluer des mécanismes
  anti-spoofing / détection de présentation avant toute interprétation du
  scénario mono-modalité comme résistance à une attaque physique.
- **Biais et équité :** collecter des métadonnées explicites et consenties,
  puis analyser FAR/FRR/EER par sous-groupe avec des effectifs adaptés ;
  l'absence de métadonnées actuelles n'est pas une preuve d'équité.
- **Calibration et seuils :** disposer d'assez de paires DEV/TEST pour réduire
  les résolutions empiriques, calibrer la marge `delta`, viser une zone REVIEW
  réellement utile (les seuils `t_low`/`t_high` actuels sont distants d'une ULP)
  et confirmer ou infirmer un gain de fusion avec intervalles de confiance.
- **Robustesse et SOCOFing :** intégrer des altérations réelles ou validées et
  SOCOFing si son usage est autorisé, en conservant des paires non synthétiques
  et des effectifs suffisants.
- **Ingénierie et performance :** optimiser l'extraction d'empreinte pour le
  profil bimodal (au-delà des cibles de latence sur ce poste), tester la
  latence hors `TestClient` (réseau, TLS, défi cryptographique réel) et viser
  une charge 1:N avec références réelles plutôt que synthétiques dupliquées.
- **Reproductibilité :** conserver `summary.json` comme source unique de
  vérité, vérifier ses empreintes et refuser toute modification des paramètres
  gelés dans l'évaluation finale.
"""


def build_and_write(
    *,
    test_dir: Path = DEFAULT_TEST_DIR,
    summary_path: Path = DEFAULT_SUMMARY_PATH,
    evaluation_path: Path = DEFAULT_EVALUATION_PATH,
    calibration_metadata_path: Path = CALIBRATION_METADATA_PATH,
) -> dict[str, Any]:
    summary = build_summary(
        test_dir=test_dir,
        calibration_metadata_path=calibration_metadata_path,
        validate_freeze=True,
    )
    _atomic_write(
        summary_path,
        json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
    )
    on_disk = json.loads(summary_path.read_text(encoding="utf-8"))
    _atomic_write(evaluation_path, render_evaluation_markdown(on_disk))
    return on_disk


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Construit eval/results/test/summary.json et docs/evaluation.md."
    )
    parser.add_argument("--test-dir", type=Path, default=DEFAULT_TEST_DIR)
    parser.add_argument("--summary", type=Path, default=DEFAULT_SUMMARY_PATH)
    parser.add_argument("--evaluation", type=Path, default=DEFAULT_EVALUATION_PATH)
    args = parser.parse_args()
    summary = build_and_write(
        test_dir=args.test_dir,
        summary_path=args.summary,
        evaluation_path=args.evaluation,
    )
    print(f"Résumé écrit : {args.summary}")
    print(f"Rapport écrit : {args.evaluation}")
    print(
        "Clés : "
        + ", ".join(
            key for key in REQUIRED_SUMMARY_KEYS if key in summary
        )
    )


if __name__ == "__main__":
    main()

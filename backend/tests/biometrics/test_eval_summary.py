"""Tests de cohérence du résumé TEST et du rapport docs/evaluation.md (T21.8)."""

from __future__ import annotations

import hashlib
import importlib
import json
import re
import sys
from pathlib import Path

import pytest

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
if str(REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(REPOSITORY_ROOT))

build_summary = importlib.import_module("eval.build_summary")
TEST_DIR = REPOSITORY_ROOT / "eval" / "results" / "test"
SUMMARY_PATH = TEST_DIR / "summary.json"
EVALUATION_PATH = REPOSITORY_ROOT / "docs" / "evaluation.md"


def _load(path: Path) -> dict[str, object]:
    return json.loads(path.read_text(encoding="utf-8"))


def test_parse_bootstrap_metadata_reads_published_counts() -> None:
    text = (
        "Bootstrap non paramétrique par sujet : `1000` tirages, graine `42`. "
        "Rééchantillonnage des `2` sujets avec remise ; les paires partageant "
        "un sujet sont conservées comme dépendantes. Tirages valides : `494` ; "
        "tirages indéfinis (absence de paires genuines ou imposteurs) : `506`."
    )
    parsed = build_summary.parse_bootstrap_metadata(text)
    assert parsed == {
        "draws": 1000,
        "seed": 42,
        "subjects_resampled": 2,
        "valid_replicates": 494,
        "undefined_replicates": 506,
        "confidence_intervals_reported": False,
    }
    with pytest.raises(ValueError):
        build_summary.parse_bootstrap_metadata("texte sans métadonnées")


def test_load_comparison_rows_converts_empty_values_to_none(
    tmp_path: Path,
) -> None:
    path = tmp_path / "comparison.csv"
    path.write_text(
        "modality,eer,auc,eer_ci_low\n"
        "face,0.0,1.0,\n"
        "fusion,0.25,0.8,0.1\n",
        encoding="utf-8",
    )
    rows = build_summary.load_comparison_rows(path)
    assert rows[0] == {"modality": "face", "eer": 0.0, "auc": 1.0, "eer_ci_low": None}
    assert rows[1]["eer_ci_low"] == 0.1


def test_summary_schema_and_mandatory_limitations() -> None:
    summary = _load(SUMMARY_PATH)
    for key in build_summary.REQUIRED_SUMMARY_KEYS:
        assert key in summary
    assert summary["split"] == "test"
    limitations = "\n".join(summary["limitations"])
    for keyword in (
        "Sujets chimériques",
        "Surestimation possible du gain de fusion",
        "SOCOFing",
        "Faible effectif",
        "Acquisition éloignée",
        "liveness",
        "API synthétiques",
        "Zone REVIEW",
        "absence de biais",
        "Identification 1:N",
    ):
        assert keyword in limitations
    assert summary["freeze"]["review_band"]["effectively_empty"] is True
    assert summary["freeze"]["review_band"]["width_in_ulps"] == pytest.approx(
        1.0, abs=1e-3
    )


def test_summary_matches_source_artifacts() -> None:
    summary = _load(SUMMARY_PATH)
    metrics = _load(TEST_DIR / "metrics_test.json")
    identification = _load(TEST_DIR / "identification_test.json")
    exclusions = _load(TEST_DIR / "exclusions_test.json")
    robustness = _load(TEST_DIR / "robustness.json")
    bias = _load(TEST_DIR / "bias.json")
    attack = _load(TEST_DIR / "attack_single_modality.json")
    api = _load(TEST_DIR / "api_consistency.json")
    run_summary = _load(TEST_DIR / "run_summary.json")

    assert summary["verification"]["metrics"] == metrics["modalities"]
    assert summary["identification"] == identification
    assert summary["exclusions"] == exclusions
    assert summary["bias"] == bias
    assert summary["single_modality_attack"] == attack
    assert summary["protocol"]["run_stages"] == run_summary["stages"]
    assert summary["dataset"]["test_excluded_samples"] == exclusions[
        "excluded_samples"
    ]
    assert summary["dataset"]["test_eligible_samples"] == exclusions[
        "eligible_samples"
    ]
    assert summary["robustness"]["condition_count"] == len(
        robustness["conditions"]
    )
    assert summary["robustness"]["conditions_with_unavailable_eer"] == sum(
        not condition["available"] for condition in robustness["conditions"]
    )
    assert summary["robustness"]["socofing"] == robustness["socofing"]
    assert summary["api_consistency"]["checks"] == api["checks"]
    assert summary["api_consistency"]["latency"] == api["latency"]
    assert summary["api_consistency"]["leak_checks"] == api["leak_checks"]
    assert summary["api_consistency"]["offline_consistency"] == api[
        "offline_consistency"
    ]
    assert "details" not in summary["api_consistency"]["probes"]
    expected_bootstrap = build_summary.parse_bootstrap_metadata(
        (TEST_DIR / "comparison.md").read_text(encoding="utf-8")
    )
    assert summary["comparison"]["bootstrap"] == expected_bootstrap

    for relative, digest in summary["artifacts_sha256"].items():
        artifact = TEST_DIR / relative
        assert artifact.is_file(), relative
        actual = hashlib.sha256(artifact.read_bytes()).hexdigest()
        assert actual == digest, relative


def test_docs_evaluation_is_rendered_exactly_from_summary() -> None:
    summary = _load(SUMMARY_PATH)
    generated = build_summary.render_evaluation_markdown(summary)
    published = EVALUATION_PATH.read_text(encoding="utf-8")
    assert published == generated
    for section in range(1, 11):
        assert f"## {section}." in published


def test_summary_and_evaluation_contain_no_raw_biometric_identifiers() -> None:
    texts = [
        SUMMARY_PATH.read_text(encoding="utf-8"),
        EVALUATION_PATH.read_text(encoding="utf-8"),
    ]
    patterns = (
        r"SUBJ_\d",
        r"SAMPLE_\d",
        r"P-[A-Z0-9]{16}",
        r"C:\\\\Users\\\\",
        r"\.jpg",
        r"\.tif",
    )
    for text in texts:
        for pattern in patterns:
            assert re.search(pattern, text) is None, pattern

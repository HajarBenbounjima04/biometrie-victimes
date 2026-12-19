"""Tests synthétiques du scénario d'attaque mono-modalité T21.7."""

from __future__ import annotations

import csv
import importlib
import json
import math
import sys
from pathlib import Path

import pytest

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
if str(REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(REPOSITORY_ROOT))

attack = importlib.import_module("eval.single_modality_attack")
Thresholds = importlib.import_module("app.decision.thresholds").Thresholds
MinMaxNormalizer = importlib.import_module("app.biometrics.fusion").MinMaxNormalizer


def _thresholds() -> object:
    return Thresholds(
        t_low=0.4,
        t_high=0.5,
        delta=0.05,
        single_modality_bump=0.1,
        version="test-version",
        provisional=False,
    )


def test_weight_settings_covers_full_sweep_and_sums_to_one() -> None:
    settings = attack.weight_settings()
    assert len(settings) == 21
    assert settings[0] == (0.0, 1.0)
    assert settings[-1] == (1.0, 0.0)
    assert all(math.isclose(wf + wp, 1.0) for wf, wp in settings)
    assert settings[13] == (0.65, 0.35)
    with pytest.raises(ValueError):
        attack.weight_settings(0)


def test_score_trials_uses_inclusive_low_and_high_boundaries() -> None:
    thresholds = _thresholds()
    summary = attack._score_trials([0.39, 0.4, 0.45, 0.5, 0.6], thresholds)
    assert summary["trials"] == 5
    assert summary["accept_count"] == 2
    assert summary["review_count"] == 2
    assert summary["reject_count"] == 1
    assert summary["accept_rate"] == pytest.approx(0.4)
    assert summary["accept_or_review_rate"] == pytest.approx(0.8)
    assert summary["min_fused_score"] == pytest.approx(0.39)
    assert summary["max_fused_score"] == pytest.approx(0.6)

    empty = attack._score_trials([], thresholds)
    assert empty["trials"] == 0
    assert empty["accept_rate"] is None


def test_evaluate_weight_setting_separates_attacks_and_references() -> None:
    face_normalizer = MinMaxNormalizer.from_dict({"min": 0.0, "max": 1.0})
    fp_normalizer = MinMaxNormalizer.from_dict({"min": 0.0, "max": 1.0})
    arguments = {
        "genuine_face_scores": [1.0],
        "impostor_face_scores": [0.0],
        "genuine_fingerprint_scores": [1.0],
        "impostor_fingerprint_scores": [0.0],
        "genuine_pairs": [(1.0, 1.0)],
        "impostor_pairs": [(0.0, 0.0)],
        "face_normalizer": face_normalizer,
        "fingerprint_normalizer": fp_normalizer,
        "thresholds": _thresholds(),
    }
    balanced = attack.evaluate_weight_setting(
        **arguments, face_weight=0.65, fingerprint_weight=0.35
    )
    assert balanced["w_face"] == 0.65
    scenarios = balanced["scenarios"]
    assert scenarios[
        "attack_face_genuine_fingerprint_impostor"
    ]["accept_count"] == 1
    assert scenarios[
        "attack_face_genuine_fingerprint_impostor"
    ]["mean_fused_score"] == pytest.approx(0.65)
    assert scenarios[
        "attack_face_impostor_fingerprint_genuine"
    ]["mean_fused_score"] == pytest.approx(0.35)
    assert scenarios["reference_genuine_both"]["accept_count"] == 1
    assert scenarios["reference_impostor_both"]["accept_count"] == 0

    face_only = attack.evaluate_weight_setting(
        **arguments, face_weight=1.0, fingerprint_weight=0.0
    )
    assert face_only["scenarios"][
        "attack_face_genuine_fingerprint_impostor"
    ]["accept_count"] == 1
    assert face_only["scenarios"][
        "attack_face_impostor_fingerprint_genuine"
    ]["accept_count"] == 0

    with pytest.raises(ValueError):
        attack.evaluate_weight_setting(
            **arguments, face_weight=0.6, fingerprint_weight=0.5
        )


def _write_scores(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = [
        ["SUBJ_001", "SAMPLE_0001", "SUBJ_001", "SAMPLE_0002", "genuine", "0.9", "0.04"],
        ["SUBJ_002", "SAMPLE_0001", "SUBJ_002", "SAMPLE_0002", "genuine", "0.8", "0.03"],
        ["SUBJ_001", "SAMPLE_0001", "SUBJ_002", "SAMPLE_0002", "impostor", "-0.1", "0.0"],
    ]
    with path.open("w", encoding="utf-8", newline="") as scores_file:
        writer = csv.writer(scores_file)
        writer.writerow(
            [
                "subject_a",
                "sample_a",
                "subject_b",
                "sample_b",
                "label",
                "face_score",
                "fp_score",
            ]
        )
        writer.writerows(rows)


def test_run_single_modality_analysis_writes_aggregates_without_identities(
    tmp_path: Path,
) -> None:
    scores_path = tmp_path / "scores_test.csv"
    _write_scores(scores_path)
    output_dir = tmp_path / "out"
    figures_dir = output_dir / "figures"
    report = attack.run_single_modality_analysis(
        scores_path=scores_path,
        output_dir=output_dir,
        figures_dir=figures_dir,
        validate_freeze=False,
    )
    assert report["frozen"] is True
    assert report["frozen_weights"] == {"face": 0.65, "fingerprint": 0.35}
    assert len(report["weight_settings"]) == 21
    assert report["genuine_pairs"] == 2
    assert report["impostor_pairs"] == 1
    assert (
        report["frozen_weight_summary"]["w_face"] == 0.65
    )
    for filename in (
        "attack_single_modality.json",
        "attack_single_modality.csv",
        "attack_single_modality.md",
        "figures/attack_single_modality.png",
    ):
        assert (output_dir / filename).is_file()
    for filename in (
        "attack_single_modality.json",
        "attack_single_modality.csv",
        "attack_single_modality.md",
    ):
        text = (output_dir / filename).read_text(encoding="utf-8")
        assert "SUBJ_001" not in text
        assert "SUBJ_002" not in text
        assert "SAMPLE_0001" not in text
    json_report = json.loads(
        (output_dir / "attack_single_modality.json").read_text(encoding="utf-8")
    )
    assert json_report == report
    assert "liveness" in (output_dir / "attack_single_modality.md").read_text(
        encoding="utf-8"
    )
    saved_csv_bytes = (output_dir / "attack_single_modality.csv").read_bytes()
    assert b"\r\n" not in saved_csv_bytes
    assert saved_csv_bytes.endswith(b"\n")

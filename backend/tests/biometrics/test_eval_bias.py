"""Tests synthétiques de l'analyse de sous-groupes T21.6."""

from __future__ import annotations

import csv
import importlib
import json
import sys
from pathlib import Path

import pytest

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
if str(REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(REPOSITORY_ROOT))

bias = importlib.import_module("eval.bias")
EvalPair = importlib.import_module("eval.test_evaluation").TestPair


def test_discover_dimensions_keeps_only_explicit_extra_columns() -> None:
    dimensions = bias.discover_dimensions(
        ["subject_id", "split", "face_paths", "finger_paths", "age_group"],
        ["region", "subject_id"],
    )
    assert dimensions == ["age_group", "region"]


def test_load_manifest_metadata_reads_explicit_columns_only(tmp_path: Path) -> None:
    manifest = tmp_path / "subjects.csv"
    manifest.write_text(
        "subject_id,split,face_paths,finger_paths,age_group\n"
        "SUBJ_001,test,a.jpg,b.tif,young\n"
        "SUBJ_002,test,c.jpg,d.tif,\n",
        encoding="utf-8",
    )
    columns, values, inventory = bias.load_manifest_metadata(manifest)
    assert columns == [
        "subject_id",
        "split",
        "face_paths",
        "finger_paths",
        "age_group",
    ]
    assert values == {"SUBJ_001": {"age_group": "young"}}
    assert inventory["manifest_extra_dimensions"] == ["age_group"]
    assert inventory["manifest_split_counts"] == {"test": 2}


def test_load_explicit_metadata_requires_subject_id(tmp_path: Path) -> None:
    path = tmp_path / "subject_metadata.csv"
    path.write_text("subject_id,region\nSUBJ_001,north\n", encoding="utf-8")
    columns, values = bias.load_explicit_metadata(path)
    assert columns == ["region"]
    assert values == {"SUBJ_001": {"region": "north"}}

    bad = tmp_path / "bad.csv"
    bad.write_text("other,region\nSUBJ_001,north\n", encoding="utf-8")
    with pytest.raises(ValueError, match="subject_id"):
        bias.load_explicit_metadata(bad)


def test_analyze_subgroups_keeps_only_same_group_impostor_pairs() -> None:
    pairs = [
        EvalPair("S1", "SAMPLE_0001", "S1", "SAMPLE_0002", "genuine", 0.9, 0.04, 0.6),
        EvalPair("S2", "SAMPLE_0001", "S2", "SAMPLE_0002", "genuine", 0.8, 0.03, 0.5),
        EvalPair("S1", "SAMPLE_0001", "S2", "SAMPLE_0002", "impostor", -0.2, 0.0, 0.1),
        EvalPair("S1", "SAMPLE_0001", "S3", "SAMPLE_0001", "impostor", -0.3, 0.0, 0.15),
    ]
    metadata = {
        "S1": {"region": "north"},
        "S2": {"region": "north"},
        "S3": {"region": "south"},
    }
    results = bias.analyze_subgroups(
        pairs,
        metadata,
        ["region"],
        t_high=0.4351748722883717,
        far_target=0.014925373134328358,
    )
    region = results["region"]
    assert region["available"] is True
    assert region["covered_subjects"] == 3
    assert region["missing_pairs"] == 0
    assert region["cross_group_impostor_pairs_excluded"] == 1
    assert set(region["groups"]) == {"north"}
    north = region["groups"]["north"]
    assert north["subjects"] == 2
    assert north["samples"] == 4
    for modality in ("face", "fingerprint", "fusion"):
        assert north[modality]["genuine_pairs"] == 2
        assert north[modality]["impostor_pairs"] == 1
        assert north[modality]["available"] is True
        assert north[modality]["eer"] is not None


def test_analyze_subgroups_marks_missing_side_impostors_unavailable() -> None:
    pairs = [
        EvalPair("S1", "SAMPLE_0001", "S1", "SAMPLE_0002", "genuine", 0.9, 0.04, 0.6),
        EvalPair("S1", "SAMPLE_0001", "S2", "SAMPLE_0001", "impostor", -0.2, 0.0, 0.1),
    ]
    metadata = {"S1": {"region": "north"}}
    results = bias.analyze_subgroups(
        pairs,
        metadata,
        ["region"],
        t_high=0.5,
        far_target=0.01,
    )
    north = results["region"]["groups"]["north"]
    assert north["face"]["impostor_pairs"] == 0
    assert north["face"]["available"] is False
    assert north["face"]["eer"] is None


def _write_scores(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)
    with (path / "scores_test.csv").open(
        "w", encoding="utf-8", newline=""
    ) as scores_file:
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
        writer.writerow(
            ["S1", "SAMPLE_0001", "S1", "SAMPLE_0002", "genuine", "0.9", "0.04"]
        )
        writer.writerow(
            ["S2", "SAMPLE_0001", "S2", "SAMPLE_0002", "genuine", "0.8", "0.03"]
        )
        writer.writerow(
            ["S1", "SAMPLE_0001", "S2", "SAMPLE_0002", "impostor", "-0.2", "0.0"]
        )


def test_run_bias_analysis_reports_metadata_absence_without_inference(
    tmp_path: Path,
) -> None:
    manifest = tmp_path / "subjects.csv"
    manifest.write_text(
        "subject_id,split,face_paths,finger_paths\n"
        "S1,test,Alice.jpg,101_1.tif\n"
        "S2,test,Bob.jpg,102_1.tif\n",
        encoding="utf-8",
    )
    _write_scores(tmp_path)
    output_dir = tmp_path / "out"
    report = bias.run_bias_analysis(
        manifest_path=manifest,
        metadata_path=tmp_path / "subject_metadata.csv",
        scores_path=tmp_path / "scores_test.csv",
        output_dir=output_dir,
        validate_freeze=False,
    )
    assert report["subgroups_available"] is False
    assert report["dimensions_detected"] == []
    assert report["absence_of_data_is_not_absence_of_bias"] is True
    assert "absence" in report["conclusion"].lower()
    written = json.loads((output_dir / "bias.json").read_text(encoding="utf-8"))
    assert written == report
    markdown = (output_dir / "bias.md").read_text(encoding="utf-8")
    assert "aucune conclusion" in markdown.lower()
    assert "dimensions analysées : aucune" in markdown.lower()


def test_run_bias_analysis_uses_explicit_metadata_when_available(
    tmp_path: Path,
) -> None:
    manifest = tmp_path / "subjects.csv"
    manifest.write_text(
        "subject_id,split,face_paths,finger_paths\n"
        "S1,test,a.jpg,101_1.tif\n"
        "S2,test,b.jpg,102_1.tif\n",
        encoding="utf-8",
    )
    metadata = tmp_path / "subject_metadata.csv"
    metadata.write_text(
        "subject_id,region\nS1,north\nS2,north\n",
        encoding="utf-8",
    )
    scores_dir = tmp_path / "in"
    _write_scores(scores_dir)
    report = bias.run_bias_analysis(
        manifest_path=manifest,
        metadata_path=metadata,
        scores_path=scores_dir / "scores_test.csv",
        output_dir=tmp_path / "out",
        validate_freeze=False,
    )
    assert report["dimensions_detected"] == ["region"]
    assert report["dimensions_analyzed"] == ["region"]
    assert report["subgroups_available"] is True
    assert report["subgroup_results"]["region"]["groups"]["north"]["samples"] == 4

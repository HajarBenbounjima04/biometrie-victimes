# eval/test_prepare_dataset.py
"""Tests unitaires pour eval/prepare_dataset.py sur arborescences factices."""

from __future__ import annotations

import csv
import importlib.util
import sys
from pathlib import Path

import pytest

EVAL_DIR = Path(__file__).resolve().parent
if str(EVAL_DIR) not in sys.path:
    sys.path.insert(0, str(EVAL_DIR))

_SPEC = importlib.util.spec_from_file_location("prepare_dataset", EVAL_DIR / "prepare_dataset.py")
_MOD = importlib.util.module_from_spec(_SPEC)
assert _SPEC and _SPEC.loader
_SPEC.loader.exec_module(_MOD)

build_chimeric_rows = _MOD.build_chimeric_rows
validate_rows = _MOD.validate_rows
write_subjects_csv = _MOD.write_subjects_csv


def _create_fake_biodata(root: Path) -> Path:
    """Crée un faux DATA_DIR avec des sujets complets et incomplets."""
    lfw = root / "lfw" / "lfw_funneled"
    fvc = root / "fvc" / "FVC2000_DB1_B"
    fvc.mkdir(parents=True)

    # 4 personnes complètes (>= 4 images) + 1 incomplète (1 image)
    for name, count in [
        ("Alice_A", 4),
        ("Bob_B", 5),
        ("Carol_C", 4),
        ("Dave_D", 4),
        ("Incomplete_Face", 1),
    ]:
        pdir = lfw / name
        pdir.mkdir(parents=True)
        for i in range(1, count + 1):
            (pdir / f"{name}_{i:04d}.jpg").write_bytes(b"\xff\xd8\xff\xe0fake")

    # 4 doigts complets (>= 4 images) + 1 doigt incomplet (1 image)
    for finger_id, count in [(101, 4), (102, 6), (103, 4), (104, 4), (105, 1)]:
        for i in range(1, count + 1):
            (fvc / f"{finger_id}_{i}.tif").write_bytes(b"II*\x00fake")

    return root


def test_excludes_incomplete_subjects_and_validates_paths(tmp_path: Path) -> None:
    data_dir = _create_fake_biodata(tmp_path)
    rows = build_chimeric_rows(data_dir, n_subjects=4, min_samples=4, seed=42)

    assert len(rows) == 4
    assert sum(1 for r in rows if r["split"] == "dev") == 2
    assert sum(1 for r in rows if r["split"] == "test") == 2

    all_paths = ";".join(f"{r['face_paths']};{r['finger_paths']}" for r in rows)
    assert "Incomplete_Face" not in all_paths
    assert "105_" not in all_paths
    for r in rows:
        assert len(r["face_paths"].split(";")) == 4
        assert len(r["finger_paths"].split(";")) == 4


def test_deterministic_across_two_runs(tmp_path: Path) -> None:
    data_dir = _create_fake_biodata(tmp_path)
    rows1 = build_chimeric_rows(data_dir, n_subjects=4, min_samples=4, seed=42)
    rows2 = build_chimeric_rows(data_dir, n_subjects=4, min_samples=4, seed=42)

    out1 = write_subjects_csv(rows1, tmp_path / "run1.csv")
    out2 = write_subjects_csv(rows2, tmp_path / "run2.csv")
    assert out1.read_text(encoding="utf-8") == out2.read_text(encoding="utf-8")

    with out1.open(encoding="utf-8") as f:
        header = next(csv.reader(f))
    assert header == ["subject_id", "split", "face_paths", "finger_paths"]


def test_detects_dev_test_overlap(tmp_path: Path) -> None:
    data_dir = _create_fake_biodata(tmp_path)
    rows = build_chimeric_rows(data_dir, n_subjects=4, min_samples=4, seed=42)
    # Dupliquer un sujet dev dans test pour provoquer un chevauchement
    duplicated = dict(rows[0])
    duplicated["split"] = "test" if rows[0]["split"] == "dev" else "dev"
    rows.append(duplicated)

    with pytest.raises(AssertionError, match="Chevauchement dev/test"):
        validate_rows(rows, data_dir)

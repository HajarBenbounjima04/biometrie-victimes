# eval/test_config.py
"""Tests unitaires pour la configuration de l'evaluation T18."""

from __future__ import annotations

import sys
from pathlib import Path

EVAL_DIR = Path(__file__).resolve().parent
if str(EVAL_DIR) not in sys.path:
    sys.path.insert(0, str(EVAL_DIR))

import config as eval_config  # noqa: E402
import inspect_datasets as eval_inspect  # noqa: E402


def test_paths_are_inside_eval_directory() -> None:
    assert eval_config.CACHE_DIR.is_relative_to(EVAL_DIR)
    assert eval_config.RESULTS_DIR.is_relative_to(EVAL_DIR)
    assert eval_config.CACHE_DIR == EVAL_DIR / "cache"
    assert eval_config.RESULTS_DIR == EVAL_DIR / "results"


def test_evaluation_parameters_are_positive() -> None:
    assert eval_config.SEED == 42
    assert 0.0 <= eval_config.FAR_TARGET <= 1.0
    assert 0.0 <= eval_config.FRR_TARGET <= 1.0
    assert eval_config.MAX_IMPOSTOR_PAIRS > 0


def test_relative_data_dir_resolves_against_project_root(
    monkeypatch, tmp_path: Path
) -> None:
    project_root = tmp_path / "project"
    project_root.mkdir()
    other_cwd = tmp_path / "other"
    other_cwd.mkdir()
    monkeypatch.chdir(other_cwd)

    resolved = eval_config.resolve_data_dir_path(
        "./datasets", project_root=project_root
    )

    assert resolved == (project_root / "datasets").resolve()
    assert resolved != (other_cwd / "datasets").resolve()


def test_default_relative_data_dir_uses_project_root(
    monkeypatch, tmp_path: Path
) -> None:
    monkeypatch.chdir(tmp_path)

    resolved = eval_config.resolve_data_dir_path("./datasets")

    assert resolved == (eval_config.PROJECT_ROOT / "datasets").resolve()


def test_absolute_data_dir_is_preserved(tmp_path: Path) -> None:
    absolute_dir = tmp_path / "custom_data"

    resolved = eval_config.resolve_data_dir_path(
        str(absolute_dir), project_root=tmp_path / "project"
    )

    assert resolved == absolute_dir.resolve()


def test_environment_data_dir_overrides_env_file(tmp_path: Path) -> None:
    project_root = tmp_path / "project"
    project_root.mkdir()
    env_file = project_root / ".env"
    env_file.write_text("DATA_DIR=./depuis_fichier\n", encoding="utf-8")

    from_environment = eval_config.resolve_configured_data_dir(
        env_file=env_file,
        environ={"DATA_DIR": "./depuis_environnement"},
        project_root=project_root,
    )
    from_file = eval_config.resolve_configured_data_dir(
        env_file=env_file,
        environ={},
        project_root=project_root,
    )

    assert from_environment == (project_root / "depuis_environnement").resolve()
    assert from_file == (project_root / "depuis_fichier").resolve()


def test_inspect_datasets_reads_data_dir_from_env_file(
    monkeypatch, tmp_path: Path
) -> None:
    project_root = tmp_path / "project"
    data_dir = project_root / "datasets"
    data_dir.mkdir(parents=True)
    env_file = project_root / ".env"
    env_file.write_text("DATA_DIR=./datasets\n", encoding="utf-8")
    other_cwd = tmp_path / "other"
    other_cwd.mkdir()
    monkeypatch.setattr(eval_inspect, "PROJECT_ROOT", project_root)
    monkeypatch.delenv("DATA_DIR", raising=False)
    monkeypatch.chdir(other_cwd)

    resolved = eval_inspect.resolve_data_dir(env_file=env_file)

    assert resolved == data_dir.resolve()


def test_inspect_datasets_resolves_env_relative_to_project_root(
    monkeypatch, tmp_path: Path
) -> None:
    project_root = tmp_path / "project"
    (project_root / "datasets").mkdir(parents=True)
    other_cwd = tmp_path / "other"
    other_cwd.mkdir()
    monkeypatch.setattr(eval_inspect, "PROJECT_ROOT", project_root)
    monkeypatch.setenv("DATA_DIR", "./datasets")
    monkeypatch.chdir(other_cwd)

    assert eval_inspect.resolve_data_dir() == (project_root / "datasets").resolve()


def test_inspect_datasets_explicit_data_dir_is_cwd_relative(
    monkeypatch, tmp_path: Path
) -> None:
    project_root = tmp_path / "project"
    project_root.mkdir()
    other_cwd = tmp_path / "other"
    other_cwd.mkdir()
    (other_cwd / "datasets").mkdir()
    monkeypatch.setattr(eval_inspect, "PROJECT_ROOT", project_root)
    monkeypatch.delenv("DATA_DIR", raising=False)
    monkeypatch.chdir(other_cwd)

    resolved = eval_inspect.resolve_data_dir(explicit=Path("./datasets"))

    assert resolved == (other_cwd / "datasets").resolve()
    assert resolved != (project_root / "datasets").resolve()

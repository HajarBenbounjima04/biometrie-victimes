"""Tests de l'orchestration et des empreintes CSV T18.9."""

import importlib
import json
import sys
from pathlib import Path

import pytest

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
if str(REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(REPOSITORY_ROOT))

runner_module = importlib.import_module("eval.run_all")
run_all = runner_module.run_all


def _fake_stage_runner(results_dir: Path, commands: list[list[str]]):
    def run_stage(command: list[str], cwd: Path) -> None:
        commands.append(list(command))
        module = command[2]
        if module == "eval.compute_scores":
            (results_dir / "scores_dev.csv").write_bytes(b"fixture-score-stage-output\n")
        elif module == "eval.tune_fusion":
            (results_dir / "fusion_sweep.csv").write_bytes(b"fixture-sweep-stage-output\n")

    return run_stage


def test_run_all_runs_stages_in_order_and_writes_environment_and_summary(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(runner_module, "RESULTS_DIR", tmp_path)
    commands: list[list[str]] = []

    result = run_all(
        "dev",
        stage_runner=_fake_stage_runner(tmp_path, commands),
    )

    assert [command[2] for command in commands] == [
        "eval.compute_scores",
        "eval.tune_fusion",
        "eval.calibrate_thresholds",
        "eval.plots",
        "eval.identification",
    ]
    assert all("--split" in command and command[command.index("--split") + 1] == "dev"
               for command in commands)
    assert result.env_path.is_file()
    assert result.summary_path.is_file()
    assert "python=" in result.env_path.read_text(encoding="utf-8")

    summary = json.loads(result.summary_path.read_text(encoding="utf-8"))
    assert summary["split"] == "dev"
    assert summary["seed"] == 42
    assert set(summary["csv_sha256"]) == {
        "scores_dev.csv",
        "fusion_sweep.csv",
    }


def test_run_all_csv_hashes_match_across_two_runs(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(runner_module, "RESULTS_DIR", tmp_path)
    commands: list[list[str]] = []
    stage_runner = _fake_stage_runner(tmp_path, commands)

    first = run_all("dev", stage_runner=stage_runner)
    first_hashes = first.csv_sha256.copy()
    second = run_all("dev", stage_runner=stage_runner)

    assert second.csv_sha256 == first_hashes
    assert json.loads(first.summary_path.read_text(encoding="utf-8")) == json.loads(
        second.summary_path.read_text(encoding="utf-8")
    )


def test_run_all_rejects_test_split_before_running_stages() -> None:
    ran_stages = False

    def run_stage(command: list[str], cwd: Path) -> None:
        nonlocal ran_stages
        ran_stages = True

    with pytest.raises(ValueError, match="réservé à T21"):
        run_all("test", stage_runner=run_stage)

    assert ran_stages is False


def test_run_all_fails_if_a_stage_does_not_create_expected_csv(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(runner_module, "RESULTS_DIR", tmp_path)

    with pytest.raises(FileNotFoundError):
        run_all("dev", stage_runner=lambda command, cwd: None)

    assert not (tmp_path / "summary.json").exists()

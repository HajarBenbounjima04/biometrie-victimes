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


def _fake_test_stage_runner(commands: list[list[str]]):
    def run_stage(command: list[str], cwd: Path) -> None:
        commands.append(list(command))
        module = command[2]
        test_dir = runner_module.RESULTS_DIR / "test"
        test_dir.mkdir(parents=True, exist_ok=True)
        if module == "eval.compute_scores":
            (test_dir / "scores_test.csv").write_bytes(b"fixture-test-scores\n")
            (test_dir / "exclusions_test.json").write_text(
                '{"excluded_samples": 0}\n', encoding="utf-8"
            )
        elif module == "eval.plots":
            figures_dir = test_dir / "figures"
            figures_dir.mkdir(parents=True, exist_ok=True)
            for name in ("roc_test.png", "det_test.png", "far_frr_threshold_test.png"):
                (figures_dir / name).write_bytes(b"fixture-figure\n")
        elif module == "eval.identification":
            (test_dir / "identification_test.json").write_text(
                '{"available": true, "cmc": {"rank_1": 1.0}}\n', encoding="utf-8"
            )
        elif module == "eval.test_evaluation":
            (test_dir / "metrics_test.json").write_text(
                '{"frozen": true}\n', encoding="utf-8"
            )
        elif module == "eval.compare_modalities":
            (test_dir / "comparison.csv").write_text(
                "modality,eer\nface,0.0\n", encoding="utf-8"
            )
            (test_dir / "comparison.md").write_text(
                "# Comparaison\n", encoding="utf-8"
            )
            figures_dir = test_dir / "figures"
            figures_dir.mkdir(parents=True, exist_ok=True)
            for name in ("comparison_roc.png", "comparison_det.png"):
                (figures_dir / name).write_bytes(b"fixture-comparison-figure\n")
        elif module == "eval.robustness":
            for name, content in (
                ("robustness.csv", "condition_id,eer_fusion\nbaseline,0.0\n"),
                ("robustness.json", '{"split": "test"}\n'),
                ("robustness.md", "# Robustesse\n"),
            ):
                (test_dir / name).write_text(content, encoding="utf-8")
            figures_dir = test_dir / "figures"
            figures_dir.mkdir(parents=True, exist_ok=True)
            for name in (
                "robustness_face.png",
                "robustness_fingerprint.png",
                "robustness_fusion.png",
            ):
                (figures_dir / name).write_bytes(b"fixture-robustness-figure\n")

    return run_stage


def test_run_all_test_frozen_runs_only_non_tuning_stages_and_records_hashes(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(runner_module, "RESULTS_DIR", tmp_path)
    commands: list[list[str]] = []
    stage_runner = _fake_test_stage_runner(commands)

    first = run_all("test", frozen=True, stage_runner=stage_runner)
    second = run_all("test", frozen=True, stage_runner=stage_runner)

    modules = [command[2] for command in commands[:6]]
    assert modules == [
        "eval.compute_scores",
        "eval.plots",
        "eval.identification",
        "eval.test_evaluation",
        "eval.compare_modalities",
        "eval.robustness",
    ]
    assert "eval.tune_fusion" not in modules
    assert "eval.calibrate_thresholds" not in modules
    assert all(
        command[command.index("--split") + 1] == "test"
        for command in commands[:4]
    )
    assert first.summary_path == tmp_path / "test" / "run_summary.json"
    assert first.env_path == tmp_path / "test" / "env.txt"
    assert first.artifacts_sha256 == second.artifacts_sha256
    assert first.summary_path.read_text(encoding="utf-8") == second.summary_path.read_text(
        encoding="utf-8"
    )
    summary = json.loads(first.summary_path.read_text(encoding="utf-8"))
    assert summary["split"] == "test"
    assert summary["frozen"] is True
    assert summary["stages"] == [
        "compute_scores",
        "plots",
        "identification",
        "test_evaluation",
        "comparison",
        "robustness",
    ]
    assert set(summary["config_sha256"]) == {"fusion.json", "thresholds.json"}
    assert set(summary["artifacts_sha256"]) == {
        "scores_test.csv",
        "exclusions_test.json",
        "metrics_test.json",
        "identification_test.json",
        "comparison.csv",
        "comparison.md",
        "figures/roc_test.png",
        "figures/det_test.png",
        "figures/far_frr_threshold_test.png",
        "figures/comparison_roc.png",
        "figures/comparison_det.png",
        "robustness.csv",
        "robustness.json",
        "robustness.md",
        "figures/robustness_face.png",
        "figures/robustness_fingerprint.png",
        "figures/robustness_fusion.png",
    }


def test_run_all_test_frozen_refuses_modified_frozen_config_before_stages(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(runner_module, "RESULTS_DIR", tmp_path)
    modified_fusion = tmp_path / "fusion.json"
    modified_fusion.write_text("{}", encoding="utf-8")
    monkeypatch.setattr(runner_module, "FUSION_CONFIG_PATH", modified_fusion)
    ran_stages = False

    def run_stage(command: list[str], cwd: Path) -> None:
        nonlocal ran_stages
        ran_stages = True

    with pytest.raises(ValueError, match="modifiée après le gel"):
        run_all("test", frozen=True, stage_runner=run_stage)

    assert ran_stages is False


def test_run_all_rejects_frozen_flag_on_dev(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(runner_module, "RESULTS_DIR", tmp_path)
    with pytest.raises(ValueError, match="réservée au split test"):
        run_all("dev", frozen=True, stage_runner=lambda command, cwd: None)

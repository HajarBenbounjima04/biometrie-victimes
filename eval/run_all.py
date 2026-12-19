"""Reproducible orchestration of development and frozen test evaluation."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import subprocess
import sys
import tempfile
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

try:
    from eval.config import PROJECT_ROOT, RESULTS_DIR, SEED
    from eval.freeze_guard import (
        FUSION_CONFIG_PATH,
        THRESHOLDS_CONFIG_PATH,
        validate_frozen_configs,
    )
except ImportError:  # pragma: no cover
    from config import PROJECT_ROOT, RESULTS_DIR, SEED
    from freeze_guard import (
        FUSION_CONFIG_PATH,
        THRESHOLDS_CONFIG_PATH,
        validate_frozen_configs,
    )

ENV_PACKAGES = (
    "fastapi",
    "matplotlib",
    "numpy",
    "opencv-python",
    "pandas",
    "pydantic",
    "scikit-learn",
)

StageRunner = Callable[[Sequence[str], Path], None]


@dataclass(frozen=True)
class RunAllResult:
    split: str
    seed: int
    csv_sha256: dict[str, str]
    env_path: Path
    summary_path: Path
    artifacts_sha256: dict[str, str]


def _run_stage(command: Sequence[str], cwd: Path) -> None:
    subprocess.run(list(command), cwd=cwd, check=True)


def _stage_commands(split: str) -> list[list[str]]:
    stages = (
        ("eval.compute_scores", ["--split", split]),
        ("eval.tune_fusion", ["--split", split]),
        ("eval.calibrate_thresholds", ["--split", split]),
        ("eval.plots", ["--split", split]),
        ("eval.identification", ["--split", split]),
    )
    return [
        [sys.executable, "-m", module, *arguments]
        for module, arguments in stages
    ]


def _test_stage_commands(test_results_dir: Path) -> list[list[str]]:
    """Étapes TEST figées : aucune étape de réglage ni de calibration."""
    scores_path = test_results_dir / "scores_test.csv"
    stages = (
        (
            "eval.compute_scores",
            ["--split", "test", "--results-dir", str(test_results_dir)],
        ),
        (
            "eval.plots",
            [
                "--split",
                "test",
                "--scores",
                str(scores_path),
                "--figures-dir",
                str(test_results_dir / "figures"),
                "--frozen",
            ],
        ),
        (
            "eval.identification",
            [
                "--split",
                "test",
                "--scores",
                str(scores_path),
                "--thresholds",
                str(THRESHOLDS_CONFIG_PATH),
                "--output",
                str(test_results_dir / "identification_test.json"),
                "--frozen",
            ],
        ),
        (
            "eval.test_evaluation",
            [
                "--split",
                "test",
                "--scores",
                str(scores_path),
                "--output",
                str(test_results_dir / "metrics_test.json"),
            ],
        ),
        (
            "eval.compare_modalities",
            [
                "--scores",
                str(scores_path),
                "--output-dir",
                str(test_results_dir),
                "--figures-dir",
                str(test_results_dir / "figures"),
            ],
        ),
        (
            "eval.robustness",
            [
                "--scores",
                str(scores_path),
                "--output-dir",
                str(test_results_dir),
                "--figures-dir",
                str(test_results_dir / "figures"),
            ],
        ),
    )
    return [
        [sys.executable, "-m", module, *arguments]
        for module, arguments in stages
    ]


def _file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as input_file:
        for chunk in iter(lambda: input_file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _csv_sha256(path: Path) -> str:
    return _file_sha256(path)


def _environment_text() -> str:
    lines = [
        f"python={platform.python_version()}",
        f"platform={platform.platform()}",
    ]
    for package in ENV_PACKAGES:
        try:
            package_version = version(package)
        except PackageNotFoundError:
            package_version = "not installed"
        lines.append(f"{package}={package_version}")
    return "\n".join(lines) + "\n"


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


def run_all(
    split: str,
    *,
    frozen: bool = False,
    stage_runner: StageRunner | None = None,
) -> RunAllResult:
    """Run development stages or the frozen TEST evaluation without retuning."""
    if split == "dev":
        if frozen:
            raise ValueError("L'option --frozen est réservée au split test.")
        results_dir = Path(RESULTS_DIR)
        commands = _stage_commands(split)
        expected_csv = (
            results_dir / "scores_dev.csv",
            results_dir / "fusion_sweep.csv",
        )
        summary_path = results_dir / "summary.json"
        env_path = results_dir / "env.txt"
        stage_names = [
            "compute_scores",
            "tune_fusion",
            "calibrate_thresholds",
            "plots",
            "identification",
        ]
        artifacts: tuple[Path, ...] = expected_csv
    elif split == "test":
        if not frozen:
            raise ValueError(
                "Le mode TEST sans --frozen est réservé à T21."
            )
        validate_frozen_configs(
            fusion_path=FUSION_CONFIG_PATH,
            thresholds_path=THRESHOLDS_CONFIG_PATH,
        )
        results_dir = Path(RESULTS_DIR) / "test"
        commands = _test_stage_commands(results_dir)
        expected_csv = (results_dir / "scores_test.csv",)
        summary_path = results_dir / "run_summary.json"
        env_path = results_dir / "env.txt"
        stage_names = [
            "compute_scores",
            "plots",
            "identification",
            "test_evaluation",
            "comparison",
            "robustness",
        ]
        artifacts = (
            results_dir / "scores_test.csv",
            results_dir / "exclusions_test.json",
            results_dir / "metrics_test.json",
            results_dir / "identification_test.json",
            results_dir / "comparison.csv",
            results_dir / "comparison.md",
            results_dir / "figures" / "roc_test.png",
            results_dir / "figures" / "det_test.png",
            results_dir / "figures" / "far_frr_threshold_test.png",
            results_dir / "figures" / "comparison_roc.png",
            results_dir / "figures" / "comparison_det.png",
            results_dir / "robustness.csv",
            results_dir / "robustness.json",
            results_dir / "robustness.md",
            results_dir / "figures" / "robustness_face.png",
            results_dir / "figures" / "robustness_fingerprint.png",
            results_dir / "figures" / "robustness_fusion.png",
        )
    else:
        raise ValueError(f"Split inconnu : {split}.")

    runner = stage_runner or _run_stage
    for command in commands:
        runner(command, PROJECT_ROOT)

    csv_sha256 = {
        path.name: _csv_sha256(path)
        for path in expected_csv
    }
    artifacts_sha256 = {
        path.relative_to(results_dir).as_posix(): _csv_sha256(path)
        for path in artifacts
    }

    _atomic_write(env_path, _environment_text())
    summary: dict[str, object] = {
        "split": split,
        "seed": SEED,
        "frozen": frozen,
        "stages": stage_names,
        "csv_sha256": csv_sha256,
        "artifacts_sha256": artifacts_sha256,
        "environment_file": env_path.name,
    }
    if split == "test":
        summary["config_sha256"] = {
            "fusion.json": _file_sha256(FUSION_CONFIG_PATH),
            "thresholds.json": _file_sha256(THRESHOLDS_CONFIG_PATH),
        }
    _atomic_write(
        summary_path,
        json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
    )

    return RunAllResult(
        split=split,
        seed=SEED,
        csv_sha256=csv_sha256,
        env_path=env_path,
        summary_path=summary_path,
        artifacts_sha256=artifacts_sha256,
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Lance l'évaluation reproductible d'un split biométrique."
    )
    parser.add_argument("--split", choices=("dev", "test"), required=True)
    parser.add_argument(
        "--frozen",
        action="store_true",
        help="Exécute TEST avec les paramètres gelés, sans réglage ni calibration.",
    )
    args = parser.parse_args()

    result = run_all(args.split, frozen=args.frozen)
    print(f"Évaluation {result.split} terminée.")
    for csv_name, digest in result.csv_sha256.items():
        print(f"SHA-256 {csv_name}: {digest}")
    for artifact_name, digest in result.artifacts_sha256.items():
        if artifact_name in result.csv_sha256:
            continue
        print(f"SHA-256 {artifact_name}: {digest}")
    print(f"Environnement : {result.env_path}")
    print(f"Résumé : {result.summary_path}")


if __name__ == "__main__":
    main()

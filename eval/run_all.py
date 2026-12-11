"""Reproducible orchestration of the development evaluation pipeline."""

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
except ImportError:
    from config import PROJECT_ROOT, RESULTS_DIR, SEED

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


def _csv_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as csv_file:
        for chunk in iter(lambda: csv_file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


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
    stage_runner: StageRunner | None = None,
) -> RunAllResult:
    """Run all development stages sequentially and record reproducibility data."""
    if split != "dev":
        raise ValueError(
            "T18.9 prend en charge uniquement 'dev'; "
            "le mode 'test --frozen' est réservé à T21."
        )

    runner = stage_runner or _run_stage
    commands = _stage_commands(split)
    for command in commands:
        runner(command, PROJECT_ROOT)

    csv_paths = (
        RESULTS_DIR / f"scores_{split}.csv",
        RESULTS_DIR / "fusion_sweep.csv",
    )
    csv_sha256 = {
        path.name: _csv_sha256(path)
        for path in csv_paths
    }

    env_path = RESULTS_DIR / "env.txt"
    summary_path = RESULTS_DIR / "summary.json"
    _atomic_write(env_path, _environment_text())
    summary = {
        "split": split,
        "seed": SEED,
        "stages": [
            "compute_scores",
            "tune_fusion",
            "calibrate_thresholds",
            "plots",
            "identification",
        ],
        "csv_sha256": csv_sha256,
        "environment_file": env_path.name,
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
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Lance l'évaluation reproductible du split de développement."
    )
    parser.add_argument("--split", choices=("dev",), required=True)
    args = parser.parse_args()

    result = run_all(args.split)
    print(f"Évaluation {result.split} terminée.")
    for csv_name, digest in result.csv_sha256.items():
        print(f"SHA-256 {csv_name}: {digest}")
    print(f"Environnement : {result.env_path}")
    print(f"Résumé : {result.summary_path}")


if __name__ == "__main__":
    main()

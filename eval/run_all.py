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
    frozen: bool
    csv_sha256: dict[str, str]
    env_path: Path
    summary_path: Path


def _run_stage(command: Sequence[str], cwd: Path) -> None:
    subprocess.run(list(command), cwd=cwd, check=True)


def _stage_commands(split: str, *, frozen: bool = False) -> list[list[str]]:
    """Construit la liste des stages.

    En mode frozen (T21, split test) : tune_fusion et calibrate_thresholds
    sont exclus car les paramètres sont déjà figés sur le jeu de développement.
    """
    stages: list[tuple[str, list[str]]] = [
        ("eval.compute_scores", ["--split", split]),
    ]
    if not frozen:
        stages.extend([
            ("eval.tune_fusion", ["--split", split]),
            ("eval.calibrate_thresholds", ["--split", split]),
        ])
    stages.extend([
        ("eval.plots", ["--split", split]),
        ("eval.identification", ["--split", split]),
    ])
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
    frozen: bool = False,
    stage_runner: StageRunner | None = None,
) -> RunAllResult:
    """Run all evaluation stages sequentially and record reproducibility data.

    En mode frozen (T21, split test) : tune_fusion et calibrate_thresholds
    sont exclus car les paramètres sont déjà figés sur le jeu de développement.
    """
    if frozen and split != "test":
        raise ValueError("Le mode --frozen n'est autorisé qu'avec --split test.")
    if split == "test" and not frozen:
        raise ValueError(
            "Le split 'test' est réservé à T21 et nécessite le mode --frozen."
        )
    if split not in ("dev", "test"):
        raise ValueError(f"Split non supporté : {split!r} (attendu 'dev' ou 'test').")

    runner = stage_runner or _run_stage
    commands = _stage_commands(split, frozen=frozen)
    for command in commands:
        runner(command, PROJECT_ROOT)

    csv_paths = (
        RESULTS_DIR / f"scores_{split}.csv",
    )
    if not frozen:
        csv_paths += (RESULTS_DIR / "fusion_sweep.csv",)
    csv_sha256 = {
        path.name: _csv_sha256(path)
        for path in csv_paths
    }

    env_path = RESULTS_DIR / "env.txt"
    summary_path = RESULTS_DIR / "summary.json"
    _atomic_write(env_path, _environment_text())
    stages = ["compute_scores"]
    if not frozen:
        stages.extend(["tune_fusion", "calibrate_thresholds"])
    stages.extend(["plots", "identification"])
    summary = {
        "split": split,
        "seed": SEED,
        "frozen": frozen,
        "stages": stages,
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
        frozen=frozen,
        csv_sha256=csv_sha256,
        env_path=env_path,
        summary_path=summary_path,
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Lance l'évaluation reproductible (dev) ou figée (test, T21)."
    )
    parser.add_argument("--split", choices=("dev", "test"), required=True)
    parser.add_argument(
        "--frozen",
        action="store_true",
        help="Mode T21 : applique les paramètres figés sans ré-étalonnage (nécessite --split test).",
    )
    args = parser.parse_args()

    result = run_all(args.split, frozen=args.frozen)
    print(f"Évaluation {result.split} terminée (frozen={result.frozen}).")
    for csv_name, digest in result.csv_sha256.items():
        print(f"SHA-256 {csv_name}: {digest}")
    print(f"Environnement : {result.env_path}")
    print(f"Résumé : {result.summary_path}")


if __name__ == "__main__":
    main()

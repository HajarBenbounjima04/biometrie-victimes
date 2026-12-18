# eval/config.py
"""Configuration centralisee pour les scripts d'evaluation T18."""

from __future__ import annotations

import os
from pathlib import Path

EVAL_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = EVAL_DIR.parent
SEED = 42

CACHE_DIR = EVAL_DIR / "cache"
RESULTS_DIR = EVAL_DIR / "results"

FAR_TARGET = float(os.environ.get("FAR_TARGET", "0.01"))
FRR_TARGET = float(os.environ.get("FRR_TARGET", "0.01"))
MAX_IMPOSTOR_PAIRS = int(os.environ.get("MAX_IMPOSTOR_PAIRS", "10000"))

CACHE_DIR.mkdir(parents=True, exist_ok=True)
RESULTS_DIR.mkdir(parents=True, exist_ok=True)


def read_data_dir_from_env_file(env_file: Path | None = None) -> str:
    """Lit DATA_DIR dans le fichier .env indiqué (par défaut à la racine)."""
    candidate_env = env_file or (PROJECT_ROOT / ".env")
    if not candidate_env.is_file():
        return ""

    for line in candidate_env.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        if key.strip() == "DATA_DIR":
            return value.strip().strip('"').strip("'")
    return ""


def resolve_data_dir_path(
    raw_data_dir: str | None,
    project_root: Path = PROJECT_ROOT,
) -> Path | None:
    """Résout DATA_DIR : un chemin relatif part de la racine du projet."""
    if raw_data_dir is None:
        return None
    raw = raw_data_dir.strip()
    if not raw:
        return None
    path = Path(raw).expanduser()
    if not path.is_absolute():
        path = project_root / path
    return path.resolve()


def resolve_configured_data_dir(
    env_file: Path | None = None,
    environ: dict[str, str] | None = None,
    project_root: Path = PROJECT_ROOT,
) -> Path | None:
    """Résout DATA_DIR avec priorité à l'environnement puis au fichier .env."""
    environment = os.environ if environ is None else environ
    raw_data_dir = environment.get("DATA_DIR", "").strip() or read_data_dir_from_env_file(
        env_file or (project_root / ".env")
    )
    return resolve_data_dir_path(raw_data_dir, project_root=project_root)


DATA_DIR = resolve_configured_data_dir()

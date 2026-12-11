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


def _read_data_dir_from_env_file() -> str:
    env_file = PROJECT_ROOT / ".env"
    if not env_file.is_file():
        return ""

    for line in env_file.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        if key.strip() == "DATA_DIR":
            return value.strip().strip('"').strip("'")
    return ""


raw_data_dir = os.environ.get("DATA_DIR", "").strip() or _read_data_dir_from_env_file()
DATA_DIR = Path(raw_data_dir).expanduser().resolve() if raw_data_dir else None

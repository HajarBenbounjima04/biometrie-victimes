"""Vérification des paramètres figés et accès aux chemins d'évaluation TEST."""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.biometrics.fusion import FusionConfig, load_fusion_config
from app.decision.thresholds import Thresholds, load_thresholds

try:
    from eval.config import PROJECT_ROOT, RESULTS_DIR
except ImportError:
    from config import PROJECT_ROOT, RESULTS_DIR

FUSION_CONFIG_PATH = PROJECT_ROOT / "backend" / "config" / "fusion.json"
THRESHOLDS_CONFIG_PATH = PROJECT_ROOT / "backend" / "config" / "thresholds.json"
CALIBRATION_METADATA_PATH = RESULTS_DIR / "threshold_calibration.json"
TEST_RESULTS_DIR = RESULTS_DIR / "test"

FROZEN_FUSION_SHA256 = (
    "5db7075ac6189c198943b446b40d641523f1b37ffcc9fe1f8081da6b5470de65"
)
FROZEN_THRESHOLDS_SHA256 = (
    "2635b2491f1b601a716920671c27d8a313866c25159284a1b6556969c1f718f8"
)
FROZEN_FUSION_VERSION = "dev-tuned-2026-12-18"
FROZEN_THRESHOLDS_VERSION = "dev-calibrated-2026-12-18"


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate_frozen_configs(
    *,
    fusion_path: Path = FUSION_CONFIG_PATH,
    thresholds_path: Path = THRESHOLDS_CONFIG_PATH,
) -> tuple[FusionConfig, Thresholds]:
    """Refuse toute configuration qui ne correspond pas exactement au gel T21.1."""
    fusion_path = Path(fusion_path)
    thresholds_path = Path(thresholds_path)
    if file_sha256(fusion_path) != FROZEN_FUSION_SHA256:
        raise ValueError(
            "Configuration de fusion modifiée après le gel T21.1 : exécution refusée."
        )
    if file_sha256(thresholds_path) != FROZEN_THRESHOLDS_SHA256:
        raise ValueError(
            "Configuration de seuils modifiée après le gel T21.1 : exécution refusée."
        )
    fusion = load_fusion_config(fusion_path)
    thresholds = load_thresholds(thresholds_path)
    if fusion.provisional or fusion.version != FROZEN_FUSION_VERSION:
        raise ValueError("Version ou statut de fusion incompatible avec le gel T21.1.")
    if thresholds.provisional or thresholds.version != FROZEN_THRESHOLDS_VERSION:
        raise ValueError("Version ou statut des seuils incompatibles avec le gel T21.1.")
    return fusion, thresholds

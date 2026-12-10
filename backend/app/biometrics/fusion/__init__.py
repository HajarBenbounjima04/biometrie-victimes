"""Types publics du module de fusion."""

from .config import FusionConfig, FusionWeights, load_fusion_config
from .fuse import fuse_scores
from .normalize import MinMaxNormalizer
from .types import FusionMode, FusionResult

__all__ = [
    "FusionConfig",
    "FusionMode",
    "FusionResult",
    "FusionWeights",
    "MinMaxNormalizer",
    "fuse_scores",
    "load_fusion_config",
]

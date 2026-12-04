"""Interface publique du module empreintes (T09)."""

from .errors import (
    FP_DECODE_ERROR,
    FP_LOW_CONTRAST,
    FP_TOO_FEW_MINUTIAE,
    FP_TOO_LARGE,
    FP_TOO_SMALL,
    AcquisitionError,
)
from .features import extract_features
from .quality import QualityReport, check_quality
from .service import (
    compare,
    compare_many,
    deserialize_template,
    extract_template,
    serialize_template,
)
from .template import FingerprintTemplate

__all__ = [
    "AcquisitionError",
    "FP_DECODE_ERROR",
    "FP_LOW_CONTRAST",
    "FP_TOO_FEW_MINUTIAE",
    "FP_TOO_LARGE",
    "FP_TOO_SMALL",
    "FingerprintTemplate",
    "QualityReport",
    "compare",
    "compare_many",
    "check_quality",
    "deserialize_template",
    "extract_template",
    "extract_features",
    "serialize_template",
]

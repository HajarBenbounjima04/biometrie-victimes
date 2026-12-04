"""Interface publique du module empreintes (T09)."""

from .errors import (
    FP_DECODE_ERROR,
    FP_LOW_CONTRAST,
    FP_TOO_FEW_MINUTIAE,
    FP_TOO_LARGE,
    FP_TOO_SMALL,
    AcquisitionError,
)
from .quality import QualityReport, check_quality
from .service import (
    compare,
    compare_many,
    deserialize_template,
    extract_template,
    serialize_template,
)
from .template import FingerprintTemplate, Minutia

__all__ = [
    "AcquisitionError",
    "FP_DECODE_ERROR",
    "FP_LOW_CONTRAST",
    "FP_TOO_FEW_MINUTIAE",
    "FP_TOO_LARGE",
    "FP_TOO_SMALL",
    "FingerprintTemplate",
    "Minutia",
    "QualityReport",
    "compare",
    "compare_many",
    "check_quality",
    "deserialize_template",
    "extract_template",
    "serialize_template",
]

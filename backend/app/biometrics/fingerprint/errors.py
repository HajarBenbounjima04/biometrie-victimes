"""Codes d'erreur propres aux acquisitions d'empreintes."""

from ..errors import AcquisitionError

FP_DECODE_ERROR = "FP_DECODE_ERROR"
FP_TOO_LARGE = "FP_TOO_LARGE"
FP_TOO_SMALL = "FP_TOO_SMALL"
FP_LOW_CONTRAST = "FP_LOW_CONTRAST"
FP_TOO_FEW_MINUTIAE = "FP_TOO_FEW_MINUTIAE"

__all__ = [
    "AcquisitionError",
    "FP_DECODE_ERROR",
    "FP_LOW_CONTRAST",
    "FP_TOO_FEW_MINUTIAE",
    "FP_TOO_LARGE",
    "FP_TOO_SMALL",
]

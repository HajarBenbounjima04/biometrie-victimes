"""Décodage en mémoire des octets d'image d'empreinte."""

import cv2
import numpy as np

from .errors import (
    FP_DECODE_ERROR,
    FP_TOO_LARGE,
    FP_TOO_SMALL,
    AcquisitionError,
)

MAX_IMAGE_BYTES = 5 * 1024 * 1024
MIN_SIDE = 32
MAX_SIDE = 4096

_BMP_SIGNATURE = b"BM"
_JPEG_SIGNATURE = b"\xff\xd8\xff"
_PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
_SUPPORTED_SIGNATURES = (_BMP_SIGNATURE, _JPEG_SIGNATURE, _PNG_SIGNATURE)


def decode_image(data: bytes) -> np.ndarray:
    """Décode une image BMP, JPEG ou PNG en niveaux de gris ``uint8`` sans écrire sur disque."""
    if not isinstance(data, (bytes, bytearray)) or not data:
        raise AcquisitionError(FP_DECODE_ERROR, "empty or non-bytes payload")
    if len(data) > MAX_IMAGE_BYTES:
        raise AcquisitionError(FP_TOO_LARGE, "payload exceeds the maximum size")
    if not data.startswith(_SUPPORTED_SIGNATURES):
        raise AcquisitionError(FP_DECODE_ERROR, "unsupported image signature")

    try:
        image = cv2.imdecode(
            np.frombuffer(data, dtype=np.uint8),
            cv2.IMREAD_GRAYSCALE,
        )
    except cv2.error as exc:
        raise AcquisitionError(FP_DECODE_ERROR, "image decoding failed") from exc

    if image is None or image.ndim != 2 or image.dtype != np.uint8:
        raise AcquisitionError(FP_DECODE_ERROR, "image decoding failed")

    height, width = image.shape
    if width < MIN_SIDE or height < MIN_SIDE:
        raise AcquisitionError(FP_TOO_SMALL, "image dimensions are below the minimum")
    if width > MAX_SIDE or height > MAX_SIDE:
        raise AcquisitionError(FP_TOO_LARGE, "image dimensions exceed the maximum")

    return image

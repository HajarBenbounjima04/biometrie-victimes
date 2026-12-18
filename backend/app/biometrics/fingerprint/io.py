"""Décodage en mémoire des octets d'image d'empreinte."""

import warnings
from io import BytesIO

import cv2
import numpy as np
from PIL import Image, UnidentifiedImageError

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
_TIFF_SIGNATURES = (b"II*\x00", b"MM\x00*")
_SUPPORTED_SIGNATURES = (
    _BMP_SIGNATURE,
    _JPEG_SIGNATURE,
    _PNG_SIGNATURE,
    *_TIFF_SIGNATURES,
)


def _decode_tiff(data: bytes) -> np.ndarray:
    """Décode un TIFF classique après validation des dimensions et de l'unicité de page."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(BytesIO(data)) as image:
                if image.format != "TIFF":
                    raise AcquisitionError(FP_DECODE_ERROR, "unsupported image signature")
                if getattr(image, "n_frames", 1) != 1:
                    raise AcquisitionError(
                        FP_DECODE_ERROR, "multi-page TIFF images are not supported"
                    )
                width, height = image.size
                if width < MIN_SIDE or height < MIN_SIDE:
                    raise AcquisitionError(
                        FP_TOO_SMALL, "image dimensions are below the minimum"
                    )
                if width > MAX_SIDE or height > MAX_SIDE:
                    raise AcquisitionError(
                        FP_TOO_LARGE, "image dimensions exceed the maximum"
                    )
                image.load()
                grayscale = image if image.mode == "L" else image.convert("L")
                array = np.array(grayscale, dtype=np.uint8, copy=True)
    except AcquisitionError:
        raise
    except (Image.DecompressionBombError, Image.DecompressionBombWarning) as exc:
        raise AcquisitionError(FP_TOO_LARGE, "image dimensions exceed the maximum") from exc
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError, EOFError) as exc:
        raise AcquisitionError(FP_DECODE_ERROR, "TIFF decoding failed") from exc

    if array.ndim != 2 or array.dtype != np.uint8:
        raise AcquisitionError(FP_DECODE_ERROR, "TIFF decoding failed")
    height, width = array.shape
    if width < MIN_SIDE or height < MIN_SIDE:
        raise AcquisitionError(FP_TOO_SMALL, "image dimensions are below the minimum")
    if width > MAX_SIDE or height > MAX_SIDE:
        raise AcquisitionError(FP_TOO_LARGE, "image dimensions exceed the maximum")
    return array


def decode_image(data: bytes) -> np.ndarray:
    """Décode une image BMP, JPEG, PNG ou TIFF en niveaux de gris ``uint8`` sans disque."""
    if not isinstance(data, (bytes, bytearray)) or not data:
        raise AcquisitionError(FP_DECODE_ERROR, "empty or non-bytes payload")
    if len(data) > MAX_IMAGE_BYTES:
        raise AcquisitionError(FP_TOO_LARGE, "payload exceeds the maximum size")
    if not data.startswith(_SUPPORTED_SIGNATURES):
        raise AcquisitionError(FP_DECODE_ERROR, "unsupported image signature")
    if data.startswith(_TIFF_SIGNATURES):
        return _decode_tiff(data)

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

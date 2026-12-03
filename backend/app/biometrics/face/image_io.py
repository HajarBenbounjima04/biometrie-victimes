# backend/app/biometrics/face/image_io.py
"""Décodage sécurisé d'une image en mémoire (aucune écriture disque, RG-02)."""

import cv2
import numpy as np

from .errors import INVALID_IMAGE, FaceError

MAX_IMAGE_BYTES = 5 * 1024 * 1024  # 5 Mo
MAX_SIDE_PX = 4096
MIN_SIDE_PX = 32

_JPEG_MAGIC = b"\xff\xd8\xff"
_PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


def decode_image(data: bytes) -> np.ndarray:
    """Décode un JPEG ou PNG en tableau BGR uint8.

    Vérifie la taille, la signature (magic bytes, pas seulement l'extension)
    et les dimensions avant de rendre l'image.
    """
    if not isinstance(data, (bytes, bytearray)) or len(data) == 0:
        raise FaceError(INVALID_IMAGE, "empty or non-bytes payload")
    if len(data) > MAX_IMAGE_BYTES:
        raise FaceError(INVALID_IMAGE, f"payload too large: {len(data)} bytes")
    if not (data.startswith(_JPEG_MAGIC) or data.startswith(_PNG_MAGIC)):
        raise FaceError(INVALID_IMAGE, "unsupported file signature")

    buf = np.frombuffer(data, dtype=np.uint8)
    img = cv2.imdecode(buf, cv2.IMREAD_COLOR)
    if img is None:
        raise FaceError(INVALID_IMAGE, "decoding failed")

    height, width = img.shape[:2]
    if max(height, width) > MAX_SIDE_PX or min(height, width) < MIN_SIDE_PX:
        raise FaceError(INVALID_IMAGE, f"unsupported dimensions: {width}x{height}")
    return img

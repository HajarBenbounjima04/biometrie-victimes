"""Normalisation et amélioration déterministe des images d'empreinte."""

import cv2
import numpy as np
from fingerprint_enhancer import enhance_fingerprint

from .quality import check_quality


def preprocess(img: np.ndarray) -> np.ndarray:
    """Normalize and enhance a validated grayscale image without resizing it."""
    if not isinstance(img, np.ndarray) or img.ndim != 2 or img.dtype != np.uint8:
        raise ValueError("img must be a 2D uint8 grayscale array")

    check_quality(img)
    normalized = cv2.normalize(
        img,
        None,
        alpha=0,
        beta=np.iinfo(np.uint8).max,
        norm_type=cv2.NORM_MINMAX,
        dtype=cv2.CV_8U,
    )
    enhanced = enhance_fingerprint(normalized)

    if not isinstance(enhanced, np.ndarray) or enhanced.shape != normalized.shape:
        raise RuntimeError("fingerprint enhancer returned an unexpected shape")
    if enhanced.dtype == np.bool_:
        return enhanced.astype(np.uint8) * np.iinfo(np.uint8).max
    if enhanced.dtype == np.uint8:
        return enhanced
    raise RuntimeError("fingerprint enhancer returned an unsupported image type")

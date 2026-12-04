"""Contrôle de contraste, de surface texturée et d'orientation des crêtes."""

from dataclasses import dataclass

import numpy as np

from .errors import FP_LOW_CONTRAST, FP_TOO_SMALL, AcquisitionError
from .io import MIN_SIDE

QUALITY_MIN_SIDE = MIN_SIDE
QUALITY_MIN_GLOBAL_STD = 30.0
QUALITY_BLOCK_SIZE = 16
QUALITY_BLOCK_VARIANCE_THRESHOLD = 6000.0
QUALITY_MIN_USABLE_AREA_RATIO = 0.5
QUALITY_MIN_MEDIAN_ORIENTATION_COHERENCE = 0.3
QUALITY_COHERENCE_EPSILON = 1e-12


@dataclass(frozen=True)
class QualityReport:
    width: int
    height: int
    contrast_std: float
    usable_area_ratio: float
    median_orientation_coherence: float


def check_quality(img: np.ndarray) -> QualityReport:
    """Return image-quality metrics or reject an untextured or disorganized image."""
    if img.ndim != 2 or img.dtype != np.uint8:
        raise ValueError("img must be a 2D uint8 grayscale array")

    height, width = img.shape
    if width < QUALITY_MIN_SIDE or height < QUALITY_MIN_SIDE:
        raise AcquisitionError(FP_TOO_SMALL, "image dimensions are below the minimum")

    image = img.astype(np.float64, copy=False)
    contrast_std = float(np.std(image))

    block_size = QUALITY_BLOCK_SIZE
    block_height = height // block_size
    block_width = width // block_size
    cropped_height = block_height * block_size
    cropped_width = block_width * block_size
    blocks = image[:cropped_height, :cropped_width].reshape(
        block_height,
        block_size,
        block_width,
        block_size,
    )
    blocks = blocks.transpose(0, 2, 1, 3)
    block_variances = np.var(blocks, axis=(2, 3))
    usable_area_ratio = float(
        np.mean(block_variances > QUALITY_BLOCK_VARIANCE_THRESHOLD)
    )

    gradient_y, gradient_x = np.gradient(image)
    gradient_x_blocks = gradient_x[:cropped_height, :cropped_width].reshape(
        block_height,
        block_size,
        block_width,
        block_size,
    ).transpose(0, 2, 1, 3)
    gradient_y_blocks = gradient_y[:cropped_height, :cropped_width].reshape(
        block_height,
        block_size,
        block_width,
        block_size,
    ).transpose(0, 2, 1, 3)
    tensor_xx = np.mean(np.square(gradient_x_blocks), axis=(2, 3))
    tensor_yy = np.mean(np.square(gradient_y_blocks), axis=(2, 3))
    tensor_xy = np.mean(gradient_x_blocks * gradient_y_blocks, axis=(2, 3))
    coherence_by_block = np.sqrt(
        np.square(tensor_xx - tensor_yy) + 4 * np.square(tensor_xy)
    ) / (tensor_xx + tensor_yy + QUALITY_COHERENCE_EPSILON)
    median_orientation_coherence = float(np.median(coherence_by_block))

    if (
        contrast_std < QUALITY_MIN_GLOBAL_STD
        or usable_area_ratio < QUALITY_MIN_USABLE_AREA_RATIO
        or median_orientation_coherence < QUALITY_MIN_MEDIAN_ORIENTATION_COHERENCE
    ):
        raise AcquisitionError(FP_LOW_CONTRAST, "image quality is insufficient")

    return QualityReport(
        width=width,
        height=height,
        contrast_std=contrast_std,
        usable_area_ratio=usable_area_ratio,
        median_orientation_coherence=median_orientation_coherence,
    )

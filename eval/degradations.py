"""Dégradations d'images déterministes appliquées en mémoire pour T21.4.

Toutes les fonctions décodent les octets fournis, créent une nouvelle image en
mémoire et renvoient des octets encodés ; aucune image originale n'est modifiée
et aucun fichier dégradé n'est écrit sur disque.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import cv2
import numpy as np

FACE_BLUR_SIGMAS = (1.5, 3.0, 6.0)
FACE_NOISE_SIGMAS = (15.0, 30.0, 60.0)
FACE_OCCLUSION_FRACTIONS = (0.10, 0.20, 0.35)
FACE_JPEG_QUALITIES = (30, 15, 5)
FINGERPRINT_CROP_KEEP_FRACTIONS = (0.85, 0.70, 0.55)
FINGERPRINT_NOISE_SIGMAS = (10.0, 20.0, 40.0)
FINGERPRINT_ROTATION_DEGREES = (5.0, 15.0, 30.0)


@dataclass(frozen=True)
class DegradationSpec:
    """Description sérialisable d'un niveau de dégradation."""

    modality: str
    name: str
    level: str
    function: str
    parameters: dict[str, Any]


def _finite_positive(value: float, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{name} doit être un nombre.")
    number = float(value)
    if not math.isfinite(number) or number <= 0.0:
        raise ValueError(f"{name} doit être fini et strictement positif.")
    return number


def _decode_color(image_bytes: bytes) -> np.ndarray:
    if not isinstance(image_bytes, (bytes, bytearray)) or not image_bytes:
        raise ValueError("Les octets d'image sont vides ou invalides.")
    image = cv2.imdecode(
        np.frombuffer(bytes(image_bytes), dtype=np.uint8),
        cv2.IMREAD_COLOR,
    )
    if image is None or image.ndim != 3 or image.dtype != np.uint8:
        raise ValueError("Décodage de l'image couleur impossible.")
    return image


def _decode_grayscale(image_bytes: bytes) -> np.ndarray:
    if not isinstance(image_bytes, (bytes, bytearray)) or not image_bytes:
        raise ValueError("Les octets d'image sont vides ou invalides.")
    image = cv2.imdecode(
        np.frombuffer(bytes(image_bytes), dtype=np.uint8),
        cv2.IMREAD_GRAYSCALE,
    )
    if image is None or image.ndim != 2 or image.dtype != np.uint8:
        raise ValueError("Décodage de l'image en niveaux de gris impossible.")
    return image


def _encode_png(image: np.ndarray) -> bytes:
    success, encoded = cv2.imencode(".png", image)
    if not success:
        raise ValueError("Encodage PNG impossible.")
    return bytes(encoded.tobytes())


def _encode_jpeg(image: np.ndarray, quality: int) -> bytes:
    success, encoded = cv2.imencode(
        ".jpg",
        image,
        [int(cv2.IMWRITE_JPEG_QUALITY), quality],
    )
    if not success:
        raise ValueError("Encodage JPEG impossible.")
    return bytes(encoded.tobytes())


def gaussian_blur(image_bytes: bytes, sigma: float) -> bytes:
    """Flou gaussien de paramètre sigma (noyau déduit de sigma)."""
    validated_sigma = _finite_positive(sigma, "sigma")
    image = _decode_color(image_bytes)
    blurred = cv2.GaussianBlur(
        image,
        (0, 0),
        sigmaX=validated_sigma,
        sigmaY=validated_sigma,
    )
    return _encode_png(blurred)


def add_gaussian_noise(
    image_bytes: bytes,
    sigma: float,
    seed: int,
    *,
    grayscale: bool = False,
) -> bytes:
    """Ajoute un bruit gaussien déterministe borné dans [0, 255]."""
    validated_sigma = _finite_positive(sigma, "sigma")
    if type(seed) is not int or seed < 0:
        raise ValueError("seed doit être un entier positif ou nul.")
    image = _decode_grayscale(image_bytes) if grayscale else _decode_color(image_bytes)
    rng = np.random.default_rng(seed)
    noise = rng.normal(0.0, validated_sigma, size=image.shape)
    noisy = np.clip(np.rint(image.astype(np.float64) + noise), 0, 255).astype(np.uint8)
    return _encode_png(noisy)


def occlude_centered_square(
    image_bytes: bytes,
    area_fraction: float,
    *,
    fill_value: int = 0,
) -> bytes:
    """Masque une zone carrée centrée d'aire approximativement égale à area_fraction."""
    validated_fraction = _finite_positive(area_fraction, "area_fraction")
    if validated_fraction >= 1.0:
        raise ValueError("area_fraction doit être strictement inférieure à 1.")
    if isinstance(fill_value, bool) or not isinstance(fill_value, int):
        raise TypeError("fill_value doit être un entier.")
    if not 0 <= fill_value <= 255:
        raise ValueError("fill_value doit être compris entre 0 et 255.")
    image = _decode_color(image_bytes)
    height, width = image.shape[:2]
    side = round(math.sqrt(validated_fraction * height * width))
    side = max(1, min(side, height, width))
    top = (height - side) // 2
    left = (width - side) // 2
    occluded = image.copy()
    occluded[top : top + side, left : left + side] = fill_value
    return _encode_png(occluded)


def jpeg_low_quality(image_bytes: bytes, quality: int) -> bytes:
    """Recompresse l'image en JPEG avec la qualité demandée (1..100)."""
    if isinstance(quality, bool) or not isinstance(quality, int):
        raise TypeError("quality doit être un entier.")
    if not 1 <= quality <= 100:
        raise ValueError("quality doit être comprise entre 1 et 100.")
    image = _decode_color(image_bytes)
    return _encode_jpeg(image, quality)


def crop_centered(image_bytes: bytes, keep_fraction: float) -> bytes:
    """Recadre au centre en conservant keep_fraction de chaque dimension."""
    validated_fraction = _finite_positive(keep_fraction, "keep_fraction")
    if validated_fraction > 1.0:
        raise ValueError("keep_fraction doit être inférieur ou égal à 1.")
    image = _decode_grayscale(image_bytes)
    height, width = image.shape
    new_height = max(1, round(height * validated_fraction))
    new_width = max(1, round(width * validated_fraction))
    top = (height - new_height) // 2
    left = (width - new_width) // 2
    cropped = image[top : top + new_height, left : left + new_width].copy()
    return _encode_png(cropped)


def rotate_grayscale(image_bytes: bytes, angle_degrees: float) -> bytes:
    """Rotation dans le plan autour du centre, fond noir, dimensions conservées."""
    if isinstance(angle_degrees, bool) or not isinstance(angle_degrees, (int, float)):
        raise TypeError("angle_degrees doit être un nombre.")
    angle = float(angle_degrees)
    if not math.isfinite(angle):
        raise ValueError("angle_degrees doit être fini.")
    image = _decode_grayscale(image_bytes)
    height, width = image.shape
    matrix = cv2.getRotationMatrix2D(
        (width / 2.0 - 0.5, height / 2.0 - 0.5),
        angle,
        1.0,
    )
    rotated = cv2.warpAffine(
        image,
        matrix,
        (width, height),
        flags=cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=0,
    )
    return _encode_png(rotated)


def detection_probe(element: Path) -> bool:
    """Indique si un élément de DATA_DIR évoque SOCOFing (nom insensible à la casse)."""
    return "socofing" in element.name.casefold()


def detect_socofing_alterations(data_dir: Path | None) -> list[Path]:
    """Retourne les entrées SOCOFing présentes à la racine de DATA_DIR, sans les ouvrir."""
    if data_dir is None:
        return []
    root = Path(data_dir)
    if not root.is_dir():
        return []
    return sorted(path for path in root.iterdir() if detection_probe(path))


def degradation_specs() -> tuple[DegradationSpec, ...]:
    """Liste fixe des niveaux T21.4 (définis avant exécution sur TEST)."""
    specs: list[DegradationSpec] = []
    for sigma in FACE_BLUR_SIGMAS:
        specs.append(
            DegradationSpec(
                modality="face",
                name="gaussian_blur",
                level=f"sigma_{sigma:g}",
                function="gaussian_blur",
                parameters={"sigma": sigma},
            )
        )
    for sigma in FACE_NOISE_SIGMAS:
        specs.append(
            DegradationSpec(
                modality="face",
                name="gaussian_noise",
                level=f"sigma_{sigma:g}",
                function="add_gaussian_noise",
                parameters={"sigma": sigma, "seed": "derived_per_sample"},
            )
        )
    for fraction in FACE_OCCLUSION_FRACTIONS:
        specs.append(
            DegradationSpec(
                modality="face",
                name="partial_occlusion",
                level=f"area_{fraction:.2f}",
                function="occlude_centered_square",
                parameters={"area_fraction": fraction, "fill_value": 0},
            )
        )
    for quality in FACE_JPEG_QUALITIES:
        specs.append(
            DegradationSpec(
                modality="face",
                name="jpeg_low_quality",
                level=f"quality_{quality}",
                function="jpeg_low_quality",
                parameters={"quality": quality},
            )
        )
    for keep in FINGERPRINT_CROP_KEEP_FRACTIONS:
        specs.append(
            DegradationSpec(
                modality="fingerprint",
                name="crop",
                level=f"keep_{keep:.2f}",
                function="crop_centered",
                parameters={"keep_fraction": keep},
            )
        )
    for sigma in FINGERPRINT_NOISE_SIGMAS:
        specs.append(
            DegradationSpec(
                modality="fingerprint",
                name="gaussian_noise",
                level=f"sigma_{sigma:g}",
                function="add_gaussian_noise",
                parameters={
                    "sigma": sigma,
                    "grayscale": True,
                    "seed": "derived_per_sample",
                },
            )
        )
    for angle in FINGERPRINT_ROTATION_DEGREES:
        specs.append(
            DegradationSpec(
                modality="fingerprint",
                name="rotation",
                level=f"angle_{angle:g}",
                function="rotate_grayscale",
                parameters={"angle_degrees": angle},
            )
        )
    return tuple(specs)

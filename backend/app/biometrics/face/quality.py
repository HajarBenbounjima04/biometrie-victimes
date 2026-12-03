# backend/app/biometrics/face/quality.py
"""Contrôle qualité du visage (cahier des charges IV.2).

Règles : un seul visage, taille >= 80 px, netteté (variance du Laplacien) au-dessus d'un seuil.
Les seuils sont des PARAMÈTRES : ``BLUR_THRESHOLD`` est une valeur de départ à calibrer
sur le jeu de développement (voir eval/spikes/t02_spike_face.py), pas une valeur validée.
"""

from dataclasses import dataclass

import cv2
import numpy as np

from ..errors import FACE_BLURRY, FACE_LOW_CONFIDENCE, FACE_TOO_SMALL, AcquisitionError

MIN_FACE_PX = 80
BLUR_THRESHOLD = 50.0  # ❓ à calibrer expérimentalement
MIN_DET_SCORE = 0.5  # ❓ à calibrer ; confiance minimale du détecteur
_SHARPNESS_SIZE = 112  # le visage est normalisé à cette taille avant la mesure


@dataclass(frozen=True)
class QualityReport:
    face_px: int  # plus petit côté de la boîte englobante
    sharpness: float  # variance du Laplacien du visage normalisé
    det_score: float  # confiance du détecteur (0..1)

    @property
    def score(self) -> float:
        """Score qualité renvoyé à l'API : confiance du détecteur, bornée à [0, 1]."""
        return float(min(1.0, max(0.0, self.det_score)))


def laplacian_variance(image_bgr: np.ndarray) -> float:
    """Variance du Laplacien (mesure classique de netteté ; élevé = net)."""
    gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY) if image_bgr.ndim == 3 else image_bgr
    return float(cv2.Laplacian(gray, cv2.CV_64F).var())


def face_sharpness(image_bgr: np.ndarray, bbox: tuple[float, float, float, float]) -> float:
    """Netteté mesurée sur le visage seul, redimensionné pour rendre le seuil comparable."""
    x1, y1, x2, y2 = (int(round(v)) for v in bbox)
    height, width = image_bgr.shape[:2]
    x1, y1 = max(0, x1), max(0, y1)
    x2, y2 = min(width, x2), min(height, y2)
    if x2 - x1 < 2 or y2 - y1 < 2:
        return 0.0
    crop = image_bgr[y1:y2, x1:x2]
    crop = cv2.resize(crop, (_SHARPNESS_SIZE, _SHARPNESS_SIZE), interpolation=cv2.INTER_AREA)
    return laplacian_variance(crop)


def assess_quality(
    image_bgr: np.ndarray,
    bbox: tuple[float, float, float, float],
    det_score: float,
    *,
    min_face_px: int = MIN_FACE_PX,
    blur_threshold: float = BLUR_THRESHOLD,
    min_det_score: float = MIN_DET_SCORE,
) -> QualityReport:
    """Rend un ``QualityReport`` ou lève ``AcquisitionError`` (trop petit / flou / peu fiable)."""
    x1, y1, x2, y2 = bbox
    face_px = int(min(x2 - x1, y2 - y1))
    if face_px < min_face_px:
        raise AcquisitionError(FACE_TOO_SMALL, f"face {face_px}px < {min_face_px}px")

    sharpness = face_sharpness(image_bgr, bbox)
    if sharpness < blur_threshold:
        raise AcquisitionError(FACE_BLURRY, f"sharpness {sharpness:.1f} < {blur_threshold}")
    if det_score < min_det_score:
        raise AcquisitionError(FACE_LOW_CONFIDENCE, f"det_score {det_score:.2f} < {min_det_score}")

    return QualityReport(face_px=face_px, sharpness=sharpness, det_score=float(det_score))

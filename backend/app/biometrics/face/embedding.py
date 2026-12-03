# backend/app/biometrics/face/embedding.py
"""Détection, alignement et embedding 512-d avec InsightFace (ArcFace, ONNX Runtime).

Les dépendances lourdes (insightface, onnxruntime) sont importées à la demande :
l'API et les tests unitaires légers fonctionnent sans elles.
Aucune image n'est écrite sur disque ; les tableaux restent en mémoire le temps de l'appel.
"""

import threading
from dataclasses import dataclass, field

import numpy as np

from ..errors import FACE_MULTIPLE, FACE_NONE, AcquisitionError, ModelUnavailableError
from .image_io import decode_image
from .quality import BLUR_THRESHOLD, MIN_FACE_PX, QualityReport, assess_quality
from .score import normalize_embedding

DEFAULT_MODEL = "buffalo_l"
DEFAULT_DET_SIZE = (640, 640)


@dataclass(frozen=True)
class FaceDescriptor:
    """Résultat d'extraction. ``embedding`` n'apparaît jamais dans repr/logs."""

    embedding: np.ndarray = field(repr=False)
    quality: QualityReport


class FaceEmbedder:
    """Charge le modèle une seule fois (thread-safe) puis extrait des descripteurs."""

    def __init__(
        self,
        model_name: str = DEFAULT_MODEL,
        det_size: tuple[int, int] = DEFAULT_DET_SIZE,
        model_root: str | None = None,
        min_face_px: int = MIN_FACE_PX,
        blur_threshold: float = BLUR_THRESHOLD,
    ) -> None:
        self._model_name = model_name
        self._det_size = det_size
        self._model_root = model_root
        self._min_face_px = min_face_px
        self._blur_threshold = blur_threshold
        self._app = None
        self._lock = threading.Lock()

    def _ensure_loaded(self):
        if self._app is not None:
            return self._app
        with self._lock:
            if self._app is None:
                try:
                    from insightface.app import FaceAnalysis

                    kwargs = {"root": self._model_root} if self._model_root else {}
                    app = FaceAnalysis(
                        name=self._model_name,
                        allowed_modules=["detection", "recognition"],
                        providers=["CPUExecutionProvider"],
                        **kwargs,
                    )
                    app.prepare(ctx_id=-1, det_size=self._det_size)
                except Exception as exc:  # modèle absent, import impossible, poids corrompus
                    raise ModelUnavailableError(f"{type(exc).__name__}: {exc}") from exc
                self._app = app
        return self._app

    def extract_from_array(self, image_bgr: np.ndarray) -> FaceDescriptor:
        """Extrait le descripteur d'une image BGR. Lève ``AcquisitionError`` si inexploitable."""
        app = self._ensure_loaded()
        faces = app.get(image_bgr)
        if len(faces) == 0:
            raise AcquisitionError(FACE_NONE, "no face detected")
        if len(faces) > 1:
            raise AcquisitionError(FACE_MULTIPLE, f"{len(faces)} faces detected")

        face = faces[0]
        bbox = tuple(float(v) for v in face.bbox[:4])
        quality = assess_quality(
            image_bgr,
            bbox,
            float(face.det_score),
            min_face_px=self._min_face_px,
            blur_threshold=self._blur_threshold,
        )
        embedding = normalize_embedding(face.embedding)
        return FaceDescriptor(embedding=embedding, quality=quality)

    def extract(self, image_bytes: bytes) -> FaceDescriptor:
        """Extrait le descripteur d'un JPEG/PNG reçu en mémoire (flux d'enrôlement/vérif)."""
        image = decode_image(image_bytes)
        try:
            return self.extract_from_array(image)
        finally:
            del image  # l'image brute n'est jamais conservée (RG-02)

# backend/app/biometrics/face/service.py
"""Interface publique du module visage (contrat PLAN_M2 §2), utilisée par l'API et la fusion.

Rien ici ne touche la base, le disque ou le réseau : octets d'image -> gabarit -> score.
"""

import numpy as np

from .embedding import FaceDescriptor, FaceEmbedder
from .matcher import compare, compare_many
from .quality import QualityReport
from .template import (
    FaceTemplate,
    deserialize_template,
    make_template,
    serialize_template,
)

_embedder: FaceEmbedder | None = None


def get_embedder() -> FaceEmbedder:
    """Instance unique du modèle (chargement coûteux, fait une seule fois par processus)."""
    global _embedder
    if _embedder is None:
        _embedder = FaceEmbedder()
    return _embedder


def set_embedder(embedder: FaceEmbedder | None) -> None:
    """Remplace le moteur (tests avec faux moteur, ou préchauffage au démarrage)."""
    global _embedder
    _embedder = embedder


def extract_embedding_array(image_bytes: bytes) -> np.ndarray:
    """Image JPEG/PNG -> vecteur 512-d normalisé. Lève ``AcquisitionError`` si inexploitable."""
    descriptor: FaceDescriptor = get_embedder().extract(image_bytes)
    return descriptor.embedding


def extract_template_with_quality(image_bytes: bytes) -> tuple[FaceTemplate, QualityReport]:
    """Comme ``extract_template``, avec le rapport qualité (à renvoyer à l'opérateur à l'enrôlement)."""
    descriptor: FaceDescriptor = get_embedder().extract(image_bytes)
    return make_template(descriptor.embedding), descriptor.quality


def extract_template(image_bytes: bytes) -> FaceTemplate:
    """Image JPEG/PNG -> ``FaceTemplate``. Lève ``AcquisitionError`` si inexploitable."""
    return make_template(extract_embedding_array(image_bytes))


__all__ = [
    "FaceTemplate",
    "compare",
    "compare_many",
    "deserialize_template",
    "extract_embedding_array",
    "extract_template",
    "extract_template_with_quality",
    "get_embedder",
    "serialize_template",
    "set_embedder",
]

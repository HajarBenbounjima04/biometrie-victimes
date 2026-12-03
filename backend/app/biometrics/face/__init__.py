# backend/app/biometrics/face/__init__.py
"""Module visage (T08). Interface publique utilisée par api (T13/T15) et fusion (T14)."""

from functools import lru_cache

from .embedding import FaceDescriptor, FaceEmbedder
from .errors import FaceError
from .quality import QualityReport
from .score import (
    EMBEDDING_DIM,
    cosine_score,
    embedding_from_bytes,
    embedding_to_bytes,
)


@lru_cache(maxsize=1)
def get_embedder() -> FaceEmbedder:
    """Instance unique du modèle (chargement coûteux, fait une seule fois par processus)."""
    return FaceEmbedder()


__all__ = [
    "EMBEDDING_DIM",
    "FaceDescriptor",
    "FaceEmbedder",
    "FaceError",
    "QualityReport",
    "cosine_score",
    "embedding_from_bytes",
    "embedding_to_bytes",
    "get_embedder",
]

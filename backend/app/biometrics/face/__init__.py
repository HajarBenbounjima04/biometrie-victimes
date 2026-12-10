# backend/app/biometrics/face/__init__.py
"""Module visage (T08). Interface publique : voir ``service.py``."""

from .quality import QualityReport
from .score import EMBEDDING_DIM, cosine_score, embedding_from_bytes, embedding_to_bytes
from .service import (
    FaceTemplate,
    compare,
    compare_many,
    deserialize_template,
    extract_embedding_array,
    extract_template,
    extract_template_with_quality,
    get_embedder,
    serialize_template,
)

__all__ = [
    "EMBEDDING_DIM",
    "FaceTemplate",
    "QualityReport",
    "compare",
    "compare_many",
    "cosine_score",
    "deserialize_template",
    "embedding_from_bytes",
    "embedding_to_bytes",
    "extract_embedding_array",
    "extract_template",
    "extract_template_with_quality",
    "get_embedder",
    "serialize_template",
]

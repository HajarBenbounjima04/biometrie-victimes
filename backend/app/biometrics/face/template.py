# backend/app/biometrics/face/template.py
"""Gabarit visage versionné et sa sérialisation (octets à chiffrer par storage, T10).

Format (2049 octets) : 1 octet de version (=1) + 512 float32 little-endian, norme L2 = 1.
La désérialisation est stricte : toute entrée hors format lève ``TemplateError`` (pas de pickle).
"""

from dataclasses import dataclass, field

import numpy as np

from ..errors import TemplateError
from .score import EMBEDDING_BYTES, normalize_embedding

TEMPLATE_VERSION = 1
SERIALIZED_BYTES = 1 + EMBEDDING_BYTES
_NORM_TOLERANCE = 1e-3


@dataclass(frozen=True)
class FaceTemplate:
    """Gabarit de visage. ``embedding`` n'apparaît jamais dans repr/logs."""

    version: int
    embedding: np.ndarray = field(repr=False, compare=False)


def make_template(embedding: object) -> FaceTemplate:
    return FaceTemplate(version=TEMPLATE_VERSION, embedding=normalize_embedding(embedding))


def serialize_template(template: FaceTemplate) -> bytes:
    if template.version != TEMPLATE_VERSION:
        raise TemplateError(f"unsupported version {template.version}")
    vec = normalize_embedding(template.embedding)
    return bytes([TEMPLATE_VERSION]) + vec.astype("<f4").tobytes()


def deserialize_template(data: bytes) -> FaceTemplate:
    if not isinstance(data, (bytes, bytearray)) or len(data) != SERIALIZED_BYTES:
        raise TemplateError("bad serialized length")
    if data[0] != TEMPLATE_VERSION:
        raise TemplateError(f"unsupported version {data[0]}")
    vec = np.frombuffer(bytes(data[1:]), dtype="<f4")
    if not np.all(np.isfinite(vec)):
        raise TemplateError("non-finite values")
    norm = float(np.linalg.norm(vec.astype(np.float64)))
    if abs(norm - 1.0) > _NORM_TOLERANCE:
        raise TemplateError(f"norm {norm:.4f} is not 1")
    return FaceTemplate(version=TEMPLATE_VERSION, embedding=normalize_embedding(vec))

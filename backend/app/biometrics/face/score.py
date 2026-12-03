# backend/app/biometrics/face/score.py
"""Descripteur visage : validation, comparaison (cosinus) et sérialisation.

Ce module ne connaît ni la base ni l'API. Les octets produits par
``embedding_to_bytes`` sont ce que ``storage`` (T10) chiffrera en AES-256-GCM.
"""

import numpy as np

from .errors import INVALID_EMBEDDING, FaceError

EMBEDDING_DIM = 512
EMBEDDING_BYTES = EMBEDDING_DIM * 4  # float32


def normalize_embedding(vector: object) -> np.ndarray:
    """Valide (forme 512, valeurs finies, norme non nulle) et normalise en L2 (float32)."""
    arr = np.asarray(vector, dtype=np.float64)
    if arr.shape != (EMBEDDING_DIM,):
        raise FaceError(INVALID_EMBEDDING, f"bad shape {arr.shape}")
    if not np.all(np.isfinite(arr)):
        raise FaceError(INVALID_EMBEDDING, "non-finite values")
    norm = float(np.linalg.norm(arr))
    if norm < 1e-12:
        raise FaceError(INVALID_EMBEDDING, "zero norm")
    return (arr / norm).astype(np.float32)


def cosine_score(a: object, b: object) -> float:
    """Similarité cosinus entre deux descripteurs, dans [-1, 1] (1 = identiques)."""
    va = normalize_embedding(a).astype(np.float64)
    vb = normalize_embedding(b).astype(np.float64)
    return float(np.clip(np.dot(va, vb), -1.0, 1.0))


def embedding_to_bytes(embedding: object) -> bytes:
    """Sérialise en 2048 octets (float32 little-endian) pour le chiffrement par storage."""
    return normalize_embedding(embedding).astype("<f4").tobytes()


def embedding_from_bytes(data: bytes) -> np.ndarray:
    """Opération inverse de ``embedding_to_bytes`` (après déchiffrement en mémoire)."""
    if len(data) != EMBEDDING_BYTES:
        raise FaceError(INVALID_EMBEDDING, f"bad length {len(data)}")
    return normalize_embedding(np.frombuffer(data, dtype="<f4"))

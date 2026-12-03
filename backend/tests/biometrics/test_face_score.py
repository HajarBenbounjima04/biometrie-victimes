# backend/tests/biometrics/test_face_score.py
import numpy as np
import pytest

from app.biometrics.face import (
    EMBEDDING_DIM,
    cosine_score,
    embedding_from_bytes,
    embedding_to_bytes,
)
from app.biometrics.face.errors import INVALID_EMBEDDING, FaceError


def _vec(seed: int) -> np.ndarray:
    return np.random.default_rng(seed).normal(size=EMBEDDING_DIM)


def test_identical_vectors_score_one():
    v = _vec(1)
    assert cosine_score(v, v) == pytest.approx(1.0, abs=1e-6)


def test_opposite_vectors_score_minus_one():
    v = _vec(2)
    assert cosine_score(v, -v) == pytest.approx(-1.0, abs=1e-6)


def test_orthogonal_vectors_score_zero():
    a = np.zeros(EMBEDDING_DIM)
    b = np.zeros(EMBEDDING_DIM)
    a[0], b[1] = 1.0, 1.0
    assert cosine_score(a, b) == pytest.approx(0.0, abs=1e-9)


def test_score_is_scale_invariant_and_symmetric():
    a, b = _vec(3), _vec(4)
    assert cosine_score(a, b) == pytest.approx(cosine_score(10 * a, 0.1 * b), abs=1e-6)
    assert cosine_score(a, b) == pytest.approx(cosine_score(b, a), abs=1e-9)


@pytest.mark.parametrize(
    "bad",
    [np.zeros(EMBEDDING_DIM), np.ones(10), np.full(EMBEDDING_DIM, np.nan), np.full(EMBEDDING_DIM, np.inf)],
)
def test_invalid_embeddings_are_rejected(bad):
    with pytest.raises(FaceError) as exc:
        cosine_score(bad, _vec(5))
    assert exc.value.code == INVALID_EMBEDDING


def test_bytes_roundtrip_preserves_score():
    v = _vec(6)
    data = embedding_to_bytes(v)
    assert len(data) == EMBEDDING_DIM * 4
    assert cosine_score(v, embedding_from_bytes(data)) == pytest.approx(1.0, abs=1e-6)


def test_bytes_wrong_length_rejected():
    with pytest.raises(FaceError):
        embedding_from_bytes(b"\x00" * 10)

# backend/tests/biometrics/test_face_embedder.py
"""Tests avec le vrai modèle InsightFace (téléchargement ~280 Mo la première fois).

Désactivés par défaut pour garder la CI légère. Pour les lancer :
    pip install -r requirements-face.txt
    FACE_MODEL_TESTS=1 pytest tests/biometrics/test_face_embedder.py -q

Limite assumée : « même personne » est simulé ici par des variantes de la MÊME photo.
Le vrai critère genuine/impostor sur des personnes différentes est mesuré avec LFW
par eval/spikes/t02_spike_face.py.
"""

import os

import cv2
import numpy as np
import pytest

pytestmark = pytest.mark.skipif(
    os.getenv("FACE_MODEL_TESTS") != "1", reason="set FACE_MODEL_TESTS=1 to run model tests"
)

pytest.importorskip("insightface")

from app.biometrics.errors import FACE_MULTIPLE, FACE_NONE, AcquisitionError  # noqa: E402
from app.biometrics.face import EMBEDDING_DIM, cosine_score  # noqa: E402
from app.biometrics.face.embedding import FaceEmbedder  # noqa: E402


def _group_photo() -> np.ndarray:
    import insightface.data as d

    path = os.path.join(os.path.dirname(d.__file__), "images", "t1.jpg")
    img = cv2.imread(path)
    assert img is not None
    return img


@pytest.fixture(scope="module")
def embedder() -> FaceEmbedder:
    return FaceEmbedder()


@pytest.fixture(scope="module")
def persons(embedder) -> list[np.ndarray]:
    """Un visage seul par personne, recadré depuis la photo de groupe."""
    img = _group_photo()
    faces = embedder._ensure_loaded().get(img)
    crops = []
    for f in faces:
        x1, y1, x2, y2 = f.bbox[:4]
        w, h = x2 - x1, y2 - y1
        xa, xb = int(max(0, x1 - 0.6 * w)), int(min(img.shape[1], x2 + 0.6 * w))
        ya, yb = int(max(0, y1 - 0.6 * h)), int(min(img.shape[0], y2 + 0.6 * h))
        crops.append(img[ya:yb, xa:xb])
    assert len(crops) >= 4
    return crops


def _encode(img: np.ndarray) -> bytes:
    ok, buf = cv2.imencode(".png", img)
    assert ok
    return buf.tobytes()


def test_embedding_is_512d_and_l2_normalized(embedder, persons):
    result = embedder.extract(_encode(persons[0]))
    assert result.embedding.shape == (EMBEDDING_DIM,)
    assert result.embedding.dtype == np.float32
    assert float(np.linalg.norm(result.embedding)) == pytest.approx(1.0, abs=1e-4)
    assert "embedding" not in repr(result)


def test_same_person_scores_higher_than_other_person(embedder, persons):
    ref = embedder.extract(_encode(persons[0])).embedding
    variants = [
        cv2.flip(persons[0], 1),
        cv2.convertScaleAbs(persons[0], alpha=1.15, beta=10),
        cv2.resize(persons[0], None, fx=1.3, fy=1.3, interpolation=cv2.INTER_CUBIC),
    ]
    genuine = [cosine_score(ref, embedder.extract(_encode(v)).embedding) for v in variants]
    impostor = [cosine_score(ref, embedder.extract(_encode(p)).embedding) for p in persons[1:]]
    assert min(genuine) > max(impostor)
    assert min(genuine) > 0.6


def test_blank_image_has_no_face(embedder):
    blank = np.full((300, 300, 3), 127, dtype=np.uint8)
    with pytest.raises(AcquisitionError) as exc:
        embedder.extract(_encode(blank))
    assert exc.value.code == FACE_NONE


def test_group_photo_is_rejected(embedder):
    with pytest.raises(AcquisitionError) as exc:
        embedder.extract(_encode(_group_photo()))
    assert exc.value.code == FACE_MULTIPLE


def test_blurred_face_is_rejected(embedder, persons):
    blurred = cv2.GaussianBlur(persons[0], (0, 0), 6)
    with pytest.raises(AcquisitionError):
        embedder.extract(_encode(blurred))

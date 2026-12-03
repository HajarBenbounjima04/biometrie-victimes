# backend/tests/biometrics/test_face_contract.py
"""Contrat PLAN_M2 §2 : gabarit versionné, sérialisation stricte, 1:1, 1:N, service (faux moteur)."""

import numpy as np
import pytest

from app.biometrics.errors import AcquisitionError, TemplateError
from app.biometrics.face import service
from app.biometrics.face.embedding import FaceDescriptor
from app.biometrics.face.matcher import compare, compare_many
from app.biometrics.face.quality import QualityReport
from app.biometrics.face.template import (
    SERIALIZED_BYTES,
    TEMPLATE_VERSION,
    deserialize_template,
    make_template,
    serialize_template,
)


def _tpl(seed: int):
    return make_template(np.random.default_rng(seed).normal(size=512))


def test_roundtrip_preserves_template():
    t = _tpl(1)
    data = serialize_template(t)
    assert len(data) == SERIALIZED_BYTES
    assert data[0] == TEMPLATE_VERSION
    assert compare(t, deserialize_template(data)) == pytest.approx(1.0, abs=1e-6)


def test_repr_hides_embedding():
    assert "array" not in repr(_tpl(1))


@pytest.mark.parametrize(
    "bad",
    [b"", b"x" * 10, b"\x02" + b"\x00" * 2048, b"\x01" + b"\x00" * 2048, b"\x01" + b"\xff" * 2048],
)
def test_deserialize_rejects_invalid_input(bad):
    with pytest.raises(TemplateError):
        deserialize_template(bad)


def test_deserialize_rejects_non_bytes():
    with pytest.raises(TemplateError):
        deserialize_template("abc")  # type: ignore[arg-type]


def test_deserialize_rejects_non_unit_norm():
    raw = (np.ones(512, dtype="<f4") * 2).tobytes()
    with pytest.raises(TemplateError):
        deserialize_template(bytes([TEMPLATE_VERSION]) + raw)


def test_compare_self_and_symmetry():
    a, b = _tpl(1), _tpl(2)
    assert compare(a, a) == pytest.approx(1.0, abs=1e-6)
    assert compare(a, b) == pytest.approx(compare(b, a))
    assert -1.0 <= compare(a, b) <= 1.0


def test_compare_many_matches_compare_and_keeps_order():
    probe = _tpl(0)
    gallery = [_tpl(i) for i in range(1, 6)] + [probe]
    scores = compare_many(probe, gallery)
    assert len(scores) == 6
    assert scores[-1] == pytest.approx(1.0, abs=1e-6)
    for s, g in zip(scores, gallery, strict=True):
        assert s == pytest.approx(compare(probe, g), abs=1e-9)


def test_compare_many_empty_gallery():
    assert compare_many(_tpl(0), []) == []


class _FakeEmbedder:
    def __init__(self, vec=None, error=None):
        self.vec, self.error = vec, error

    def extract(self, image_bytes):
        if self.error:
            raise self.error
        return FaceDescriptor(
            embedding=self.vec, quality=QualityReport(face_px=120, sharpness=100.0, det_score=0.99)
        )


@pytest.fixture(autouse=True)
def _reset_service():
    yield
    service.set_embedder(None)


def test_service_extract_template_uses_engine():
    vec = _tpl(3).embedding
    service.set_embedder(_FakeEmbedder(vec=vec))  # type: ignore[arg-type]
    t = service.extract_template(b"ignored")
    assert t.version == TEMPLATE_VERSION
    assert compare(t, _tpl(3)) == pytest.approx(1.0, abs=1e-6)


def test_service_propagates_acquisition_error():
    service.set_embedder(_FakeEmbedder(error=AcquisitionError("FACE_NONE")))  # type: ignore[arg-type]
    with pytest.raises(AcquisitionError) as exc:
        service.extract_template(b"ignored")
    assert exc.value.code == "FACE_NONE"

"""T11 x T13/T15 : les actions des routes arrivent dans la chaîne d'audit et elle reste valide."""

import numpy as np
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError

from app.audit.models import AuditLog
from app.audit.verify import verify_chain
from app.biometrics.face import service
from app.biometrics.face.embedding import FaceDescriptor
from app.biometrics.face.quality import QualityReport
from app.main import app
from app.security.passwords import hash_password
from app.security.sessions import create_access_token
from app.storage.models import Operator, OperatorStatus, Role

client = TestClient(app, raise_server_exceptions=False)


class _Embedder:
    def extract(self, image_bytes: bytes) -> FaceDescriptor:
        seed = int(image_bytes.split(b"-")[1])
        vec = np.random.default_rng(seed).normal(size=512).astype(np.float32)
        return FaceDescriptor(
            embedding=vec, quality=QualityReport(face_px=120, sharpness=100.0, det_score=0.99)
        )


@pytest.fixture(autouse=True)
def fake_engine():
    service.set_embedder(_Embedder())  # type: ignore[arg-type]
    yield
    service.set_embedder(None)


def _headers(db, role: Role):
    op = Operator(
        username=f"op_{role.value.lower()}",
        pwd_hash=hash_password("SuperSecret123!"),
        totp_secret_enc="fake",
        role=role,
        status=OperatorStatus.ACTIVE,
    )
    db.add(op)
    db.commit()
    return {"Authorization": f"Bearer {create_access_token(op.id, op.role.value)}"}


def _face(n: int):
    return {"face": ("f.jpg", f"FACE-{n}".encode(), "image/jpeg")}


def test_enrol_verify_revoke_are_in_the_chain(db_session):
    enroller = _headers(db_session, Role.ENROLLER)
    admin = _headers(db_session, Role.ADMIN)
    verifier = _headers(db_session, Role.IDENTIFIER)

    p = client.post("/subjects/", files=_face(1), headers=enroller).json()["pseudonym"]
    ok = client.post("/verify", data={"pseudonym": p}, files=_face(1), headers=verifier)
    assert ok.status_code == 200
    assert client.post(f"/subjects/{p}/revoke", headers=admin).status_code == 200

    db_session.expire_all()
    actions = [r.action for r in db_session.query(AuditLog).order_by(AuditLog.id)]
    assert actions == ["ENROLL_SUBJECT", "VERIFY", "REVOKE_SUBJECT"]
    assert verify_chain(db_session).ok


def test_audit_entries_cannot_be_modified(db_session):
    enroller = _headers(db_session, Role.ENROLLER)
    client.post("/subjects/", files=_face(2), headers=enroller)

    row = db_session.query(AuditLog).first()
    row.target = "someone-else"
    with pytest.raises(IntegrityError, match="append-only"):
        db_session.commit()
    db_session.rollback()
    assert verify_chain(db_session).ok

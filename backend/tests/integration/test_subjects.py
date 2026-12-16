"""T13 : cycle de vie des sujets (faux moteur visage, pas de modèle InsightFace)."""

import numpy as np
import pytest
from app.biometrics.errors import (
    FACE_NONE,
    AcquisitionError,
    ModelUnavailableError,
    TemplateError,
)
from app.biometrics.face import deserialize_template, service
from app.biometrics.face.embedding import FaceDescriptor
from app.biometrics.face.quality import QualityReport
from app.main import app
from app.security.passwords import hash_password
from app.security.sessions import create_access_token
from app.storage import repository
from app.storage.models import (
    IdentityMap,
    Modality,
    Operator,
    OperatorStatus,
    Role,
    Subject,
    Template,
    TemplateStatus,
)
from fastapi.testclient import TestClient

client = TestClient(app, raise_server_exceptions=False)

TECH_DETAIL = "secret technical detail sharpness 12.0"


def _vec(seed: int) -> np.ndarray:
    return np.random.default_rng(seed).normal(size=512)


class FakeEmbedder:
    """Octets b'FACE-<n>' -> vecteur déterministe ; b'NONE' / b'DOWN' / b'BAD' -> erreurs."""

    def extract(self, image_bytes: bytes) -> FaceDescriptor:
        if image_bytes == b"NONE":
            raise AcquisitionError(FACE_NONE, TECH_DETAIL)
        if image_bytes == b"DOWN":
            raise ModelUnavailableError(TECH_DETAIL)
        if image_bytes == b"BAD":
            raise TemplateError(TECH_DETAIL)
        seed = int(image_bytes.split(b"-")[1])
        return FaceDescriptor(
            embedding=_vec(seed).astype(np.float32),
            quality=QualityReport(face_px=120, sharpness=100.0, det_score=0.99),
        )


@pytest.fixture(autouse=True)
def fake_engine():
    service.set_embedder(FakeEmbedder())  # type: ignore[arg-type]
    yield
    service.set_embedder(None)


@pytest.fixture
def audit(monkeypatch):
    events = []
    monkeypatch.setattr(
        "app.api.routes.subjects.record", lambda event, **kw: events.append((event, kw))
    )
    return events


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


@pytest.fixture
def enroller(db_session):
    return _headers(db_session, Role.ENROLLER)


@pytest.fixture
def admin(db_session):
    return _headers(db_session, Role.ADMIN)


@pytest.fixture
def auditor(db_session):
    return _headers(db_session, Role.AUDITOR)


@pytest.fixture
def identifier(db_session):
    return _headers(db_session, Role.IDENTIFIER)


def _enroll(headers, content=b"FACE-1", **data):
    return client.post(
        "/subjects/", files={"face": ("face.jpg", content, "image/jpeg")}, data=data, headers=headers
    )


def test_enroll_success_stores_encrypted_template(db_session, enroller):
    res = _enroll(enroller, label="Victime test")
    assert res.status_code == 201
    body = res.json()
    assert set(body) == {"pseudonym", "modality", "version", "quality", "templates"}
    assert body["modality"] == "face" and body["version"] == 1  # aucun descripteur, aucun label
    assert body["quality"] == {"face": {"face_px": 120, "sharpness": 100.0, "det_score": 0.99}}
    (tpl,) = body["templates"]
    assert tpl["modality"] == "face" and tpl["version"] == 1
    assert tpl["quality"] == {"face_px": 120, "sharpness": 100.0, "det_score": 0.99}

    stored = list(repository.iter_active_templates(db_session, Modality.FACE))
    assert len(stored) == 1
    pseudonym, modality, plaintext = stored[0]
    assert pseudonym == body["pseudonym"]
    template = deserialize_template(plaintext)
    assert np.allclose(template.embedding, _vec(1) / np.linalg.norm(_vec(1)), atol=1e-5)

    row = db_session.query(Template).one()
    assert "FACE-1" not in row.ciphertext
    identity = db_session.query(IdentityMap).one()
    assert "Victime" not in identity.label_enc


def test_enroll_records_audit_without_biometric_data(enroller, audit):
    res = _enroll(enroller)
    assert audit[-1][0] == "ENROLL_SUBJECT"
    assert audit[-1][1]["target"] == res.json()["pseudonym"]
    assert "embedding" not in str(audit)


def test_acquisition_failure_returns_422_and_creates_no_subject(db_session, enroller, audit):
    res = _enroll(enroller, content=b"NONE")
    assert res.status_code == 422
    body = res.json()
    assert body["error"] == "acquisition_failed"
    assert body["code"] == "FACE_NONE"
    assert TECH_DETAIL not in res.text
    assert db_session.query(Subject).count() == 0
    event, kw = audit[-1]
    assert event == "ENROLL_FAILED"
    assert kw["details"]["code"] == "FACE_NONE" and kw["result"] == "failure"


def test_oversized_upload_is_rejected(enroller):
    res = _enroll(enroller, content=b"x" * (5 * 1024 * 1024 + 1))
    assert res.status_code == 422
    assert res.json()["code"] == "FACE_TOO_LARGE"


def test_empty_upload_is_rejected(enroller):
    res = _enroll(enroller, content=b"")
    assert res.status_code == 422
    assert res.json()["code"] == "FACE_DECODE_ERROR"


def test_model_unavailable_is_generic_503(enroller):
    res = _enroll(enroller, content=b"DOWN")
    assert res.status_code == 503
    assert TECH_DETAIL not in res.text


def test_template_error_is_generic_500(enroller):
    res = _enroll(enroller, content=b"BAD")
    assert res.status_code == 500
    assert TECH_DETAIL not in res.text


def test_label_too_long_is_rejected(enroller):
    assert _enroll(enroller, label="x" * 201).status_code == 422


def test_missing_token_and_wrong_roles(identifier, auditor):
    assert client.post("/subjects/").status_code in (401, 403)
    assert _enroll(identifier).status_code == 403
    assert _enroll(auditor).status_code == 403


def test_reenroll_creates_new_version_and_archives_old(db_session, enroller):
    p = _enroll(enroller).json()["pseudonym"]
    res = client.put(
        f"/subjects/{p}", files={"face": ("f.jpg", b"FACE-2", "image/jpeg")}, headers=enroller
    )
    assert res.status_code == 200 and res.json()["templates"][0]["version"] == 2
    statuses = {t.version: t.status for t in db_session.query(Template).all()}
    assert statuses == {1: TemplateStatus.ARCHIVED, 2: TemplateStatus.ACTIVE}


def test_reenroll_unknown_subject_is_404(enroller):
    res = client.put(
        "/subjects/unknown", files={"face": ("f.jpg", b"FACE-2", "image/jpeg")}, headers=enroller
    )
    assert res.status_code == 404


def test_get_subject_returns_metadata_only(enroller, auditor):
    p = _enroll(enroller, label="Nom secret").json()["pseudonym"]
    res = client.get(f"/subjects/{p}", headers=auditor)
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "active"
    assert body["templates"] == [{"modality": "face", "version": 1, "status": "active"}]
    assert "Nom secret" not in res.text
    assert client.get("/subjects/unknown", headers=auditor).status_code == 404


def test_list_subjects_returns_paginated_pseudonym_metadata(enroller, auditor):
    pseudonym = _enroll(enroller, label="Nom secret").json()["pseudonym"]

    response = client.get("/subjects?limit=1&offset=0", headers=auditor)

    assert response.status_code == 200
    body = response.json()
    assert body == {
    "items": [{"pseudonym": pseudonym, "status": "active", "created_at": body["items"][0]["created_at"]}],
    "total": 1,
    "limit": 1,
    "offset": 0,
    }
    assert body["items"][0]["created_at"] is not None
    assert "Nom secret" not in response.text


def test_revoke_then_delete_flow(db_session, enroller, admin):
    p = _enroll(enroller).json()["pseudonym"]

    assert client.delete(f"/subjects/{p}", headers=admin).status_code == 409  # pas encore révoqué
    assert client.post(f"/subjects/{p}/revoke", headers=enroller).status_code == 403

    assert client.post(f"/subjects/{p}/revoke", headers=admin).json() == {"status": "revoked"}
    assert list(repository.iter_active_templates(db_session)) == []

    res = client.put(
        f"/subjects/{p}", files={"face": ("f.jpg", b"FACE-3", "image/jpeg")}, headers=enroller
    )
    assert res.status_code == 409

    assert client.delete(f"/subjects/{p}", headers=admin).json() == {"status": "deleted"}
    row = db_session.query(Template).one()
    assert row.ciphertext == "DELETED" and row.wrapped_dek == "DELETED"
    assert db_session.query(IdentityMap).count() == 0


def test_revoke_unknown_subject_is_404(admin):
    assert client.post("/subjects/unknown/revoke", headers=admin).status_code == 404
    assert client.delete("/subjects/unknown", headers=admin).status_code == 404


# ---------- empreinte, mise à jour multimodale, bout en bout (T13b) ----------


def _fp_template(seed: int):
    from app.biometrics.fingerprint.template import TEMPLATE_VERSION, FingerprintTemplate

    rng = np.random.default_rng(seed)
    return FingerprintTemplate(
        version=TEMPLATE_VERSION,
        keypoints_xy=rng.uniform(0, 200, (10, 2)).astype(np.float32),
        descriptors=rng.random((10, 128), dtype=np.float32),
        width=256,
        height=256,
    )


@pytest.fixture
def fake_fingerprint(monkeypatch):
    from app.biometrics import fingerprint

    monkeypatch.setattr(
        fingerprint, "extract_template", lambda data: _fp_template(int(data.split(b"-")[1]))
    )
    monkeypatch.setattr(
        fingerprint,
        "compare_many",
        lambda probe, refs: [
            0.9 if np.array_equal(probe.keypoints_xy, r.keypoints_xy) else 0.1 for r in refs
        ],
    )


def _enroll_files(headers, face=None, fp=None, **data):
    files = {}
    if face is not None:
        files["face"] = ("f.jpg", face, "image/jpeg")
    if fp is not None:
        files["fingerprint"] = ("fp.png", fp, "image/png")
    return client.post("/subjects/", files=files or None, data=data, headers=headers)


def test_enroll_both_modalities(db_session, enroller, fake_fingerprint):
    res = _enroll_files(enroller, face=b"FACE-1", fp=b"FP-7")
    assert res.status_code == 201
    mods = {t["modality"]: t for t in res.json()["templates"]}
    assert set(mods) == {"face", "fingerprint"}
    assert mods["face"]["quality"] is not None and mods["fingerprint"]["quality"] is None
    assert db_session.query(Template).count() == 2


def test_enroll_fingerprint_only(db_session, enroller, fake_fingerprint):
    res = _enroll_files(enroller, fp=b"FP-7")
    assert res.status_code == 201
    assert [t["modality"] for t in res.json()["templates"]] == ["fingerprint"]


def test_enroll_without_image_is_422(db_session, enroller):
    res = _enroll_files(enroller)
    assert res.status_code == 422 and res.json()["code"] == "PROBE_MISSING"
    assert db_session.query(Subject).count() == 0


def test_enroll_second_modality_failure_leaves_nothing(db_session, enroller, monkeypatch):
    from app.biometrics import fingerprint

    def boom(data):
        raise AcquisitionError("FP_LOW_CONTRAST", TECH_DETAIL)

    monkeypatch.setattr(fingerprint, "extract_template", boom)
    res = _enroll_files(enroller, face=b"FACE-1", fp=b"FP-7")
    assert res.status_code == 422 and res.json()["code"] == "FP_LOW_CONTRAST"
    assert TECH_DETAIL not in res.text
    assert db_session.query(Subject).count() == 0 and db_session.query(Template).count() == 0


def test_oversized_fingerprint_uses_fp_code(enroller):
    res = _enroll_files(enroller, fp=b"x" * (5 * 1024 * 1024 + 1))
    assert res.status_code == 422 and res.json()["code"] == "FP_TOO_LARGE"


def test_update_adds_versions_per_provided_modality(db_session, enroller, fake_fingerprint):
    p = _enroll_files(enroller, face=b"FACE-1").json()["pseudonym"]
    res = client.put(
        f"/subjects/{p}",
        files={"fingerprint": ("fp.png", b"FP-7", "image/png")},
        headers=enroller,
    )
    assert res.status_code == 200
    assert [(t["modality"], t["version"]) for t in res.json()["templates"]] == [("fingerprint", 1)]
    res = client.put(
        f"/subjects/{p}", files={"face": ("f.jpg", b"FACE-2", "image/jpeg")}, headers=enroller
    )
    assert [(t["modality"], t["version"]) for t in res.json()["templates"]] == [("face", 2)]


def test_update_on_revoked_subject_is_409(db_session, enroller):
    p = _enroll(enroller).json()["pseudonym"]
    repository.revoke_subject(db_session, p)
    res = client.put(
        f"/subjects/{p}", files={"face": ("f.jpg", b"FACE-2", "image/jpeg")}, headers=enroller
    )
    assert res.status_code == 409


def test_enrol_then_verify_end_to_end(db_session, enroller, identifier, fake_fingerprint):
    p = _enroll_files(enroller, face=b"FACE-1", fp=b"FP-7").json()["pseudonym"]
    res = client.post(
        "/verify",
        data={"pseudonym": p},
        files={
            "face": ("f.jpg", b"FACE-1", "image/jpeg"),
            "fingerprint": ("fp.png", b"FP-7", "image/png"),
        },
        headers=identifier,
    )
    assert res.status_code == 200
    body = res.json()
    assert body["zone"] == "ACCEPT" and body["mode"] == "BOTH"
    assert body["face_score"] is not None and body["finger_score"] is not None


def test_enrol_accepts_frontend_field_names(db_session, enroller, fake_fingerprint):
    res = client.post(
        "/subjects/",
        files={"image": ("f.jpg", b"FACE-1", "image/jpeg"), "finger": ("fp.png", b"FP-7", "image/png")},
        data={"label": "Sujet test"},
        headers=enroller,
    )
    body = res.json()
    assert res.status_code == 201
    assert body["modality"] == "multimodal" and body["version"] == 1
    assert set(body["quality"]) == {"face", "fingerprint"}
    assert db_session.query(Template).count() == 2


# --- GET /subjects : liste paginée pour la page Admin -------------------------------------


def test_list_subjects_is_paginated_and_hides_identity(db_session, enroller, auditor):
    created = [_enroll(enroller, label=f"Nom secret {i}").json()["pseudonym"] for i in range(3)]

    res = client.get("/subjects", params={"limit": 2, "offset": 0}, headers=auditor)
    assert res.status_code == 200
    body = res.json()
    assert body["total"] == 3
    assert body["limit"] == 2 and body["offset"] == 0
    assert len(body["items"]) == 2
    assert set(body["items"][0]) == {"pseudonym", "status", "created_at"}
    assert "Nom secret" not in res.text

    page2 = client.get("/subjects", params={"limit": 2, "offset": 2}, headers=auditor).json()
    assert len(page2["items"]) == 1
    listed = [i["pseudonym"] for i in body["items"]] + [i["pseudonym"] for i in page2["items"]]
    assert sorted(listed) == sorted(created)


def test_list_subjects_excludes_deleted_and_validates_params(db_session, enroller, admin):
    keep = _enroll(enroller).json()["pseudonym"]
    gone = _enroll(enroller).json()["pseudonym"]
    assert client.post(f"/subjects/{gone}/revoke", headers=admin).status_code == 200
    assert client.delete(f"/subjects/{gone}", headers=admin).status_code == 200

    body = client.get("/subjects", headers=admin).json()
    assert [i["pseudonym"] for i in body["items"]] == [keep]
    assert body["total"] == 1

    assert client.get("/subjects", params={"limit": 0}, headers=admin).status_code == 422
    assert client.get("/subjects", params={"limit": 1000}, headers=admin).status_code == 422
    assert client.get("/subjects", params={"offset": -1}, headers=admin).status_code == 422


def test_list_subjects_requires_authentication_and_role(db_session, identifier):
    assert client.get("/subjects").status_code in (401, 403)
    assert client.get("/subjects", headers=identifier).status_code == 403

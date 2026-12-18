"""T15 : /verify, /identify et /decisions/{id}/validate (faux moteur visage, faux appariement empreinte)."""

import importlib
import json

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.biometrics import fingerprint
from app.biometrics.errors import FACE_NONE, AcquisitionError
from app.biometrics.face import service
from app.biometrics.face.embedding import FaceDescriptor
from app.biometrics.face.quality import QualityReport
from app.biometrics.face.template import make_template
from app.biometrics.fingerprint.template import TEMPLATE_VERSION, FingerprintTemplate
from app.biometrics.fusion import FusionConfig
from app.biometrics.fusion.normalize import MinMaxNormalizer
from app.main import app
from app.security.passwords import hash_password
from app.security.sessions import create_access_token
from app.storage import repository
from app.storage.models import Decision, Modality, Operator, OperatorStatus, Role, Template

client = TestClient(app, raise_server_exceptions=False)
TECH_DETAIL = "secret technical detail"
fusion_module = importlib.import_module("app.biometrics.fusion.fuse")


@pytest.fixture(autouse=True)
def synthetic_fusion_config(monkeypatch):
    """Isole les faux moteurs des bornes calibrées sur le jeu dev."""
    config = FusionConfig.model_validate(
        {
            "weights": {"face": 0.5, "fingerprint": 0.5},
            "face_min": -1.0,
            "face_max": 1.0,
            "fp_min": 0.0,
            "fp_max": 1.0,
            "version": "test-v1",
            "provisional": True,
        }
    )
    monkeypatch.setattr(fusion_module, "_CONFIG", config)
    monkeypatch.setattr(
        fusion_module,
        "_FACE_NORMALIZER",
        MinMaxNormalizer.from_dict({"min": -1.0, "max": 1.0}),
    )
    monkeypatch.setattr(
        fusion_module,
        "_FINGERPRINT_NORMALIZER",
        MinMaxNormalizer.from_dict({"min": 0.0, "max": 1.0}),
    )


def _vec(seed: int) -> np.ndarray:
    return np.random.default_rng(seed).normal(size=512).astype(np.float32)


class FakeEmbedder:
    """b'FACE-<n>' -> vecteur n ; b'NFACE-<n>' -> son opposé (cosinus -1) ; b'NONE' -> aucun visage."""

    def extract(self, image_bytes: bytes) -> FaceDescriptor:
        if image_bytes == b"NONE":
            raise AcquisitionError(FACE_NONE, TECH_DETAIL)
        kind, seed = image_bytes.split(b"-")
        vec = _vec(int(seed)) * (-1 if kind == b"NFACE" else 1)
        return FaceDescriptor(
            embedding=vec, quality=QualityReport(face_px=120, sharpness=100.0, det_score=0.99)
        )


def _fp_template(seed: int) -> FingerprintTemplate:
    rng = np.random.default_rng(seed)
    return FingerprintTemplate(
        version=TEMPLATE_VERSION,
        keypoints_xy=rng.uniform(0, 200, (10, 2)).astype(np.float32),
        descriptors=rng.random((10, 128), dtype=np.float32),
        width=256,
        height=256,
    )


@pytest.fixture(autouse=True)
def fake_engines(monkeypatch):
    service.set_embedder(FakeEmbedder())  # type: ignore[arg-type]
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
    yield
    service.set_embedder(None)


@pytest.fixture
def audit(monkeypatch):
    events = []
    for module in ("matching", "decisions"):
        monkeypatch.setattr(
            f"app.api.routes.{module}.record", lambda event, _e=events, **kw: _e.append((event, kw))
        )
    return events


def _operator(db, role: Role) -> Operator:
    op = Operator(
        username=f"op_{role.value.lower()}",
        pwd_hash=hash_password("SuperSecret123!"),
        totp_secret_enc="fake",
        role=role,
        status=OperatorStatus.ACTIVE,
    )
    db.add(op)
    db.commit()
    return op


def _auth(op: Operator) -> dict:
    return {"Authorization": f"Bearer {create_access_token(op.id, op.role.value)}"}


@pytest.fixture
def identifier(db_session):
    return _operator(db_session, Role.IDENTIFIER)


@pytest.fixture
def idh(identifier):
    return _auth(identifier)


@pytest.fixture
def enroller_op(db_session):
    return _operator(db_session, Role.ENROLLER)


def _enroll(db, creator: Operator, face_seed=None, fp_seed=None) -> str:
    subject = repository.create_subject(db, created_by=creator.id)
    if face_seed is not None:
        data = service.serialize_template(make_template(_vec(face_seed)))
        repository.add_template(db, subject.pseudonym, Modality.FACE, data)
    if fp_seed is not None:
        data = fingerprint.serialize_template(_fp_template(fp_seed))
        repository.add_template(db, subject.pseudonym, Modality.FINGERPRINT, data)
    return subject.pseudonym


def _verify(headers, pseudonym, face=None, fp=None):
    files = {}
    if face is not None:
        files["face"] = ("f.jpg", face, "image/jpeg")
    if fp is not None:
        files["fingerprint"] = ("fp.png", fp, "image/png")
    return client.post("/verify", data={"pseudonym": pseudonym}, files=files or None, headers=headers)


def _identify(headers, face=None, fp=None, **data):
    files = {}
    if face is not None:
        files["face"] = ("f.jpg", face, "image/jpeg")
    if fp is not None:
        files["fingerprint"] = ("fp.png", fp, "image/png")
    return client.post("/identify", data=data, files=files or None, headers=headers)


# ---------- /verify ----------


def test_verify_face_match_is_accepted_and_decision_is_signed(db_session, identifier, idh, enroller_op):
    p = _enroll(db_session, enroller_op, face_seed=1)
    res = _verify(idh, p, face=b"FACE-1")
    assert res.status_code == 200
    body = res.json()
    assert body["zone"] == "ACCEPT"
    assert body["mode"]
    assert body["face_score"] == pytest.approx(1.0, abs=1e-4)
    assert body["finger_score"] is None
    assert "embedding" not in res.text
    row = db_session.get(Decision, body["decision_id"])
    assert row.kind == "verify" and row.signature and row.operator_id == identifier.id
    assert row.outcome is None  # en attente de validation humaine


def test_verify_face_mismatch_is_rejected(db_session, idh, enroller_op):
    p = _enroll(db_session, enroller_op, face_seed=1)
    assert _verify(idh, p, face=b"NFACE-1").json()["zone"] == "REJECT"


def test_verify_both_modalities(db_session, idh, enroller_op):
    p = _enroll(db_session, enroller_op, face_seed=1, fp_seed=7)
    body = _verify(idh, p, face=b"FACE-1", fp=b"FP-7").json()
    assert body["face_score"] == pytest.approx(1.0, abs=1e-4)
    assert body["finger_score"] == pytest.approx(0.9)
    assert body["fused_score"] == pytest.approx((1.0 + 0.9) / 2, abs=1e-3)
    assert body["zone"] == "ACCEPT"


def test_verify_unknown_or_revoked_subject_is_404(db_session, idh, enroller_op):
    assert _verify(idh, "P-UNKNOWN", face=b"FACE-1").status_code == 404
    p = _enroll(db_session, enroller_op, face_seed=1)
    repository.revoke_subject(db_session, p)
    assert _verify(idh, p, face=b"FACE-1").status_code == 404


def test_verify_without_image_is_422(db_session, idh, enroller_op):
    p = _enroll(db_session, enroller_op, face_seed=1)
    res = _verify(idh, p)
    assert res.status_code == 422 and res.json()["code"] == "PROBE_MISSING"


def test_verify_modality_without_reference_is_422(db_session, idh, enroller_op):
    p = _enroll(db_session, enroller_op, face_seed=1)  # pas d'empreinte enregistrée
    res = _verify(idh, p, fp=b"FP-7")
    assert res.status_code == 422 and res.json()["code"] == "NO_COMPARABLE_TEMPLATE"


def test_verify_acquisition_failure_is_audited_without_leak(db_session, idh, enroller_op, audit):
    p = _enroll(db_session, enroller_op, face_seed=1)
    res = _verify(idh, p, face=b"NONE")
    assert res.status_code == 422 and res.json()["code"] == "FACE_NONE"
    assert TECH_DETAIL not in res.text
    event, kw = audit[-1]
    assert event == "VERIFY" and kw["result"] == "failure" and kw["details"]["code"] == "FACE_NONE"


def test_verify_oversized_fingerprint_uses_fp_code(db_session, idh, enroller_op):
    p = _enroll(db_session, enroller_op, fp_seed=7)
    res = _verify(idh, p, fp=b"x" * (5 * 1024 * 1024 + 1))
    assert res.status_code == 422 and res.json()["code"] == "FP_TOO_LARGE"


def test_verify_requires_identifier_role(db_session, enroller_op):
    p = _enroll(db_session, enroller_op, face_seed=1)
    assert _verify(_auth(enroller_op), p, face=b"FACE-1").status_code == 403
    assert client.post("/verify", data={"pseudonym": p}).status_code in (401, 403)


# ---------- /identify ----------


def test_identify_ranks_the_matching_subject_first(db_session, idh, enroller_op):
    target = _enroll(db_session, enroller_op, face_seed=1)
    _enroll(db_session, enroller_op, face_seed=2)
    _enroll(db_session, enroller_op, face_seed=3)
    res = _identify(idh, face=b"FACE-1")
    assert res.status_code == 200
    body = res.json()
    top = body["candidates"][0]
    assert top["pseudonym"] == target and top["rank"] == 1 and top["zone"] == "ACCEPT"
    assert top["ambiguous"] is False and body["zone"] == "ACCEPT"
    scores = [c["fused_score"] for c in body["candidates"]]
    assert scores == sorted(scores, reverse=True)
    assert "embedding" not in res.text


def test_identify_top_k_limits_results(db_session, idh, enroller_op):
    for seed in range(1, 5):
        _enroll(db_session, enroller_op, face_seed=seed)
    assert len(_identify(idh, face=b"FACE-1", top_k="2").json()["candidates"]) == 2


@pytest.mark.parametrize("top_k", ["0", "21", "abc"])
def test_identify_rejects_bad_top_k(idh, top_k):
    assert _identify(idh, face=b"FACE-1", top_k=top_k).status_code == 422


def test_identify_empty_gallery_returns_reject(idh):
    body = _identify(idh, face=b"FACE-1").json()
    assert body["candidates"] == [] and body["zone"] == "REJECT"


def test_identify_ambiguous_top_candidates_go_to_review(db_session, idh, enroller_op):
    _enroll(db_session, enroller_op, face_seed=1)
    _enroll(db_session, enroller_op, face_seed=1)  # deux sujets quasi identiques
    body = _identify(idh, face=b"FACE-1").json()
    assert body["candidates"][0]["ambiguous"] is True
    assert body["zone"] == "REVIEW"


def test_identify_excludes_revoked_subjects(db_session, idh, enroller_op):
    p = _enroll(db_session, enroller_op, face_seed=1)
    repository.revoke_subject(db_session, p)
    assert _identify(idh, face=b"FACE-1").json()["candidates"] == []


def test_identify_skips_corrupted_template(db_session, idh, enroller_op):
    good = _enroll(db_session, enroller_op, face_seed=1)
    bad = repository.create_subject(db_session, created_by=enroller_op.id)
    repository.add_template(db_session, bad.pseudonym, Modality.FACE, b"not a template")
    body = _identify(idh, face=b"FACE-1").json()
    assert [c["pseudonym"] for c in body["candidates"]] == [good]


def test_identify_fingerprint_only_and_mixed_gallery(db_session, idh, enroller_op):
    both = _enroll(db_session, enroller_op, face_seed=1, fp_seed=7)
    _enroll(db_session, enroller_op, face_seed=2)  # sans empreinte : non comparable
    body = _identify(idh, fp=b"FP-7").json()
    assert [c["pseudonym"] for c in body["candidates"]] == [both]


def test_identify_without_image_is_422(idh):
    assert _identify(idh).json()["code"] == "PROBE_MISSING"


def test_identify_requires_identifier_role(enroller_op):
    assert _identify(_auth(enroller_op), face=b"FACE-1").status_code == 403


def test_identify_audit_has_no_biometric_data(db_session, idh, enroller_op, audit):
    _enroll(db_session, enroller_op, face_seed=1)
    _identify(idh, face=b"FACE-1")
    event, kw = audit[-1]
    assert event == "IDENTIFY" and "embedding" not in json.dumps(kw)


# ---------- validation humaine ----------


def _decision_id(db_session, idh, enroller_op):
    p = _enroll(db_session, enroller_op, face_seed=1)
    return _verify(idh, p, face=b"FACE-1").json()["decision_id"]


def test_validate_records_human_outcome(db_session, identifier, idh, enroller_op):
    did = _decision_id(db_session, idh, enroller_op)
    res = client.post(f"/decisions/{did}/validate", json={"decision": "CONFIRMED"}, headers=idh)
    assert res.status_code == 200
    assert res.json() == {"decision_id": did, "outcome": "CONFIRMED", "status": "validated"}
    db_session.expire_all()
    row = db_session.get(Decision, did)
    assert row.outcome == "CONFIRMED" and row.validated_by == identifier.id and row.validated_at


def test_validate_twice_is_409(db_session, idh, enroller_op):
    did = _decision_id(db_session, idh, enroller_op)
    client.post(f"/decisions/{did}/validate", json={"outcome": "CONFIRMED"}, headers=idh)
    res = client.post(f"/decisions/{did}/validate", json={"outcome": "REJECTED"}, headers=idh)
    assert res.status_code == 409


def test_validate_detects_tampered_decision(db_session, idh, enroller_op, audit):
    did = _decision_id(db_session, idh, enroller_op)
    row = db_session.get(Decision, did)
    row.zone = "ACCEPT" if row.zone != "ACCEPT" else "REJECT"
    db_session.commit()
    res = client.post(f"/decisions/{did}/validate", json={"outcome": "CONFIRMED"}, headers=idh)
    assert res.status_code == 409
    assert audit[-1][0] == "SIGNATURE_INVALID" and audit[-1][1]["result"] == "failure"
    db_session.expire_all()
    assert db_session.get(Decision, did).outcome is None


def test_validate_unknown_invalid_and_forbidden(db_session, idh, enroller_op):
    assert client.post("/decisions/nope/validate", json={"outcome": "CONFIRMED"}, headers=idh).status_code == 404
    did = _decision_id(db_session, idh, enroller_op)
    assert client.post(f"/decisions/{did}/validate", json={"outcome": "MAYBE"}, headers=idh).status_code == 422
    res = client.post(f"/decisions/{did}/validate", json={"outcome": "CONFIRMED"}, headers=_auth(enroller_op))
    assert res.status_code == 403


def test_templates_are_never_in_decision_rows(db_session, idh, enroller_op):
    did = _decision_id(db_session, idh, enroller_op)
    row = db_session.get(Decision, did)
    assert "embedding" not in row.candidates + row.fused_scores
    assert db_session.query(Template).count() == 1


# ---------- compatibilité avec le contrat du frontend (champs `image`/`finger`, une décision par candidat) ----------


def test_frontend_field_names_are_accepted_on_verify(db_session, idh, enroller_op):
    p = _enroll(db_session, enroller_op, face_seed=1, fp_seed=7)
    res = client.post(
        "/verify",
        data={"pseudonym": p},
        files={"face": ("f.jpg", b"FACE-1", "image/jpeg"), "finger": ("fp.png", b"FP-7", "image/png")},
        headers=idh,
    )
    body = res.json()
    assert res.status_code == 200
    assert body["finger_score"] == pytest.approx(0.9) and body["face_score"] is not None


def test_identify_gives_each_candidate_its_own_validatable_decision(db_session, idh, enroller_op):
    _enroll(db_session, enroller_op, face_seed=1)
    _enroll(db_session, enroller_op, face_seed=2)
    body = client.post(
        "/identify", files={"face": ("f.jpg", b"FACE-1", "image/jpeg")}, headers=idh
    ).json()
    assert len(body["candidates"]) == 2 and body["query_id"]
    ids = [c["decision_id"] for c in body["candidates"]]
    assert len(set(ids)) == 2
    assert {c["face_score"] is not None for c in body["candidates"]} == {True}
    rows = db_session.query(Decision).filter(Decision.query_id == body["query_id"]).all()
    assert len(rows) == 2 and all(r.signature for r in rows)
    # valider un candidat ne touche pas l'autre
    res = client.post(
        f"/decisions/{ids[0]}/validate", json={"decision": "CONFIRMED", "comment": "même personne"}, headers=idh
    )
    assert res.status_code == 200
    db_session.expire_all()
    assert db_session.get(Decision, ids[0]).outcome == "CONFIRMED"
    assert db_session.get(Decision, ids[1]).outcome is None


def test_validate_still_accepts_outcome_alias_and_rejects_bad_comment(db_session, idh, enroller_op):
    did = _decision_id(db_session, idh, enroller_op)
    assert client.post(f"/decisions/{did}/validate", json={"decision": "REJECTED", "comment": "x" * 501}, headers=idh).status_code == 422
    assert client.post(f"/decisions/{did}/validate", json={"outcome": "REJECTED"}, headers=idh).status_code == 200

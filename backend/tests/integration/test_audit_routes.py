# backend/tests/integration/test_audit_routes.py
"""Tests d'intégration API pour /audit, /audit/verify et le port d'audit."""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.api.routes.audit import router as audit_router
from app.audit.events import AuditEvent
from app.audit.models import AuditLog
from app.audit.service import append_event
from app.core.audit_port import record
from app.core.db import Base, SessionLocal, engine
from app.security.passwords import hash_password
from app.security.sessions import create_access_token
from app.storage.models import Operator, OperatorStatus, Role

test_app = FastAPI()
test_app.include_router(audit_router)
client = TestClient(test_app)


@pytest.fixture
def audit_setup():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()

    auditor = Operator(
        username="auditor_test",
        pwd_hash=hash_password("SuperSecret123!"),
        totp_secret_enc="fake_enc_secret",
        role=Role.AUDITOR,
        status=OperatorStatus.ACTIVE,
    )
    admin = Operator(
        username="admin_test_audit",
        pwd_hash=hash_password("SuperSecret123!"),
        totp_secret_enc="fake_enc_secret",
        role=Role.ADMIN,
        status=OperatorStatus.ACTIVE,
    )
    db.add_all([auditor, admin])
    db.commit()

    auditor_headers = {
        "Authorization": f"Bearer {create_access_token(auditor.id, auditor.role.value)}"
    }
    admin_headers = {
        "Authorization": f"Bearer {create_access_token(admin.id, admin.role.value)}"
    }

    yield db, auditor_headers, admin_headers

    db.close()
    Base.metadata.drop_all(bind=engine)


def test_audit_routes_require_auditor_role(audit_setup):
    _, auditor_headers, admin_headers = audit_setup

    assert client.get("/audit").status_code in (401, 403)
    assert client.get("/audit", headers=admin_headers).status_code == 403
    assert client.get("/audit/verify", headers=admin_headers).status_code == 403

    assert client.get("/audit", headers=auditor_headers).status_code == 200
    assert client.get("/audit/verify", headers=auditor_headers).status_code == 200


def test_audit_listing_filters_and_bounded_pagination(audit_setup):
    db, auditor_headers, _ = audit_setup

    append_event(db, actor="op-a", action=AuditEvent.LOGIN_SUCCESS, result="success")
    append_event(db, actor="op-b", action=AuditEvent.VERIFY, target="SUBJ_1", result="success")
    append_event(db, actor="op-a", action=AuditEvent.VERIFY, target="SUBJ_2", result="failure")
    db.commit()

    # Pagination bornée (> 200 refusé) et paramètre inconnu refusé
    assert client.get("/audit?limit=201", headers=auditor_headers).status_code == 422
    assert client.get("/audit?unknown=1", headers=auditor_headers).status_code == 422

    res = client.get("/audit?action=VERIFY&actor=op-a&limit=10&offset=0", headers=auditor_headers)
    assert res.status_code == 200
    body = res.json()
    assert body["total"] == 1
    assert len(body["items"]) == 1
    assert body["items"][0]["target"] == "SUBJ_2"

    # Vérifier qu'un GET /audit n'écrit aucune entrée supplémentaire
    assert db.query(AuditLog).count() == 3


def test_audit_verify_logs_event_and_detects_tampering(audit_setup):
    db, auditor_headers, _ = audit_setup

    record("LOGIN_SUCCESS", actor="op-1", result="success", details={"method": "totp"})
    record("VERIFY", actor="op-2", target="SUBJ_1", result="success", details={"zone": "ACCEPT"})

    res = client.get("/audit/verify", headers=auditor_headers)
    assert res.status_code == 200
    assert res.json() == {"ok": True, "checked": 2, "first_bad_id": None, "reason": None}

    # AUDIT_VERIFIED doit avoir été journalisé
    events = [r.action for r in db.query(AuditLog).order_by(AuditLog.id.asc()).all()]
    assert events == ["LOGIN_SUCCESS", "VERIFY", "AUDIT_VERIFIED"]

    # Altération directe en base après suppression des triggers
    db.execute(text("DROP TRIGGER IF EXISTS trg_audit_log_no_update"))
    db.execute(text("UPDATE audit_log SET result = 'failure' WHERE id = 1"))
    db.commit()

    bad_res = client.get("/audit/verify", headers=auditor_headers)
    assert bad_res.status_code == 200
    assert bad_res.json() == {
        "ok": False,
        "checked": 0,
        "first_bad_id": 1,
        "reason": "hash_mismatch",
    }

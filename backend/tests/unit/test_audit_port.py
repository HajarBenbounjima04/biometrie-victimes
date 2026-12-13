"""T11 : record() écrit dans la chaîne d'audit et refuse les événements hors catalogue."""

import logging

import pytest

from app.audit.models import AuditLog
from app.audit.verify import verify_chain
from app.core.audit_port import record


def test_record_appends_to_chain_and_logs(db_session, caplog):
    with caplog.at_level(logging.INFO):
        record("LOGIN_SUCCESS", actor="user1", details={"method": "password"})
    assert "LOGIN_SUCCESS" in caplog.text

    rows = db_session.query(AuditLog).all()
    assert [r.action for r in rows] == ["LOGIN_SUCCESS"]
    assert rows[0].actor == "user1"
    assert verify_chain(db_session).ok


def test_record_rejects_unknown_event(db_session):
    with pytest.raises(ValueError):
        record("TEST_EVENT", actor="user1")
    assert db_session.query(AuditLog).count() == 0

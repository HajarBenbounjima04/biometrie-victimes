# backend/tests/unit/audit/test_models.py
"""Tests unitaires d'immuabilité (append-only) sur la table audit_log."""

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DatabaseError

from app.audit.models import AuditLog


def test_audit_log_insert_and_append_only_triggers(db_session):
    entry = AuditLog(
        ts="2026-12-09T21:45:00+00:00",
        actor="op-1",
        action="LOGIN_SUCCESS",
        target=None,
        result="success",
        details="{}",
        prev_hash="0" * 64,
        hash="a" * 64,
    )
    db_session.add(entry)
    db_session.commit()
    assert entry.id is not None

    with pytest.raises(DatabaseError, match="audit_log is append-only"):
        db_session.execute(
            text("UPDATE audit_log SET result = 'failure' WHERE id = :id"),
            {"id": entry.id},
        )
        db_session.commit()
    db_session.rollback()

    with pytest.raises(DatabaseError, match="audit_log is append-only"):
        db_session.execute(
            text("DELETE FROM audit_log WHERE id = :id"),
            {"id": entry.id},
        )
        db_session.commit()
    db_session.rollback()

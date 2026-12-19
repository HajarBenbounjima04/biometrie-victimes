# backend/tests/unit/audit/test_service.py
"""Tests unitaires pour append_event (chaînage, erreurs visibles et concurrence)."""

from concurrent.futures import ThreadPoolExecutor

import pytest

from app.audit.chain import GENESIS_HASH, build_entry_fields, compute_hash
from app.audit.events import AuditEvent
from app.audit.models import AuditLog
from app.audit.service import append_event
from app.core.db import SessionLocal


def test_append_event_rejects_unknown_action(db_session):
    with pytest.raises(ValueError, match="Action d'audit inconnue"):
        append_event(db_session, actor="op-1", action="UNKNOWN_ACTION", result="success")


def test_append_event_chain_100_entries_and_prev_hash(db_session):
    for i in range(100):
        append_event(
            db_session,
            actor=f"op-{i}",
            action=AuditEvent.VERIFY,
            target=f"SUBJ_{i:03d}",
            result="success",
            details={"mode": "multimodal", "password": "ignored"},
        )
    db_session.commit()

    rows = db_session.query(AuditLog).order_by(AuditLog.id.asc()).all()
    assert len(rows) == 100
    assert rows[0].prev_hash == GENESIS_HASH
    assert "password" not in rows[0].details

    for idx, row in enumerate(rows):
        expected_prev = GENESIS_HASH if idx == 0 else rows[idx - 1].hash
        assert row.prev_hash == expected_prev
        fields = build_entry_fields(
            ts=row.ts,
            actor=row.actor,
            action=row.action,
            target=row.target,
            result=row.result,
            details=row.details,
        )
        assert row.hash == compute_hash(fields, row.prev_hash)


def test_append_event_100_concurrent_threads(db_session):
    def worker(i: int) -> int:
        session = SessionLocal()
        try:
            entry = append_event(
                session,
                actor=f"thread-{i}",
                action=AuditEvent.LOGIN_SUCCESS,
                target=None,
                result="success",
                details={"count": i},
                commit=True,
            )
            return entry.id
        finally:
            session.close()

    with ThreadPoolExecutor(max_workers=16) as pool:
        ids = list(pool.map(worker, range(100)))

    assert len(set(ids)) == 100

    rows = db_session.query(AuditLog).order_by(AuditLog.id.asc()).all()
    assert len(rows) == 100
    assert rows[0].prev_hash == GENESIS_HASH
    for idx, row in enumerate(rows):
        expected_prev = GENESIS_HASH if idx == 0 else rows[idx - 1].hash
        assert row.prev_hash == expected_prev
        fields = build_entry_fields(
            ts=row.ts,
            actor=row.actor,
            action=row.action,
            target=row.target,
            result=row.result,
            details=row.details,
        )
        assert row.hash == compute_hash(fields, row.prev_hash)

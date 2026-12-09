# backend/tests/unit/audit/test_verify.py
"""Tests de détection d'altération pour verify_chain."""

from sqlalchemy import text

from app.audit.events import AuditEvent
from app.audit.service import append_event
from app.audit.verify import verify_chain


def _seed_entries(db_session, count: int = 4) -> None:
    for i in range(count):
        append_event(
            db_session,
            actor=f"op-{i}",
            action=AuditEvent.VERIFY,
            target=f"SUBJ_{i:03d}",
            result="success",
            details={"count": i},
        )
    db_session.commit()


def _drop_triggers(db_session) -> None:
    db_session.execute(text("DROP TRIGGER IF EXISTS trg_audit_log_no_update"))
    db_session.execute(text("DROP TRIGGER IF EXISTS trg_audit_log_no_delete"))
    db_session.commit()


def test_verify_empty_chain(db_session):
    report = verify_chain(db_session)
    assert report.ok is True
    assert report.checked == 0
    assert report.first_bad_id is None
    assert report.reason is None


def test_verify_valid_chain(db_session):
    _seed_entries(db_session, 5)
    report = verify_chain(db_session)
    assert report.ok is True
    assert report.checked == 5


def test_verify_detects_modified_field(db_session):
    _seed_entries(db_session, 4)
    _drop_triggers(db_session)

    db_session.execute(text("UPDATE audit_log SET result = 'failure' WHERE id = 2"))
    db_session.commit()

    report = verify_chain(db_session)
    assert report.ok is False
    assert report.first_bad_id == 2
    assert report.reason == "hash_mismatch"


def test_verify_detects_deleted_row(db_session):
    _seed_entries(db_session, 4)
    _drop_triggers(db_session)

    db_session.execute(text("DELETE FROM audit_log WHERE id = 2"))
    db_session.commit()

    report = verify_chain(db_session)
    assert report.ok is False
    assert report.first_bad_id == 3
    assert report.reason == "gap"


def test_verify_detects_inserted_row_in_middle(db_session):
    _seed_entries(db_session, 3)
    _drop_triggers(db_session)

    # Supprimer id=2 et insérer une fausse entrée à id=2 avec un prev_hash invalide
    db_session.execute(text("DELETE FROM audit_log WHERE id = 2"))
    db_session.execute(
        text(
            "INSERT INTO audit_log (id, ts, actor, action, target, result, details, prev_hash, hash) "
            "VALUES (2, '2026-12-09T22:00:00+00:00', 'evil', 'VERIFY', NULL, 'success', '{}', :ph, :h)"
        ),
        {"ph": "f" * 64, "h": "e" * 64},
    )
    db_session.commit()

    report = verify_chain(db_session)
    assert report.ok is False
    assert report.first_bad_id == 2
    assert report.reason == "prev_mismatch"


def test_verify_detects_modified_hash(db_session):
    _seed_entries(db_session, 4)
    _drop_triggers(db_session)

    db_session.execute(
        text("UPDATE audit_log SET hash = :bad WHERE id = 2"),
        {"bad": "9" * 64},
    )
    db_session.commit()

    report = verify_chain(db_session)
    assert report.ok is False
    assert report.first_bad_id == 2
    assert report.reason == "hash_mismatch"

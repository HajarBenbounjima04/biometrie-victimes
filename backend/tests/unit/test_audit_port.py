import logging

from app.core.audit_port import record


def test_record_logs_event(caplog, db_session):
    with caplog.at_level(logging.INFO):
        record("LOGIN_SUCCESS", actor="user1", details={"key": "value"})
        assert "LOGIN_SUCCESS" in caplog.text
        assert "user1" in caplog.text

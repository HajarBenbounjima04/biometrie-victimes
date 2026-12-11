import logging

from app.core.audit_port import record


def test_record_logs_event(caplog):
    with caplog.at_level(logging.INFO):
        record("TEST_EVENT", actor="user1", details={"key": "value"})
        assert "TEST_EVENT" in caplog.text
        assert "user1" in caplog.text

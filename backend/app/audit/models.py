# backend/app/audit/models.py
"""Modèle ORM append-only pour le journal d'audit chaîné."""

from sqlalchemy import DDL, Column, Integer, String, Text, event

from app.core.db import Base


class AuditLog(Base):
    """Entrée immuable du journal d'audit chaîné par SHA-256."""

    __tablename__ = "audit_log"

    id = Column(Integer, primary_key=True, autoincrement=True)
    ts = Column(String, nullable=False)
    actor = Column(String, nullable=True, index=True)
    action = Column(String, nullable=False, index=True)
    target = Column(String, nullable=True)
    result = Column(String, nullable=False)
    details = Column(Text, nullable=False, default="{}")
    prev_hash = Column(String(64), nullable=False)
    hash = Column(String(64), nullable=False, unique=True)


_NO_UPDATE_TRIGGER = DDL(
    """
    CREATE TRIGGER IF NOT EXISTS trg_audit_log_no_update
    BEFORE UPDATE ON audit_log
    BEGIN
        SELECT RAISE(ABORT, 'audit_log is append-only');
    END;
    """
).execute_if(dialect="sqlite")

_NO_DELETE_TRIGGER = DDL(
    """
    CREATE TRIGGER IF NOT EXISTS trg_audit_log_no_delete
    BEFORE DELETE ON audit_log
    BEGIN
        SELECT RAISE(ABORT, 'audit_log is append-only');
    END;
    """
).execute_if(dialect="sqlite")

event.listen(AuditLog.__table__, "after_create", _NO_UPDATE_TRIGGER)
event.listen(AuditLog.__table__, "after_create", _NO_DELETE_TRIGGER)

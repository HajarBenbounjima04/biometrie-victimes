# backend/app/core/audit_port.py
"""Port d'audit partagé reliant les modules M1/M2/M3 au journal chaîné (T11.7)."""

import logging
from typing import Any

from app.audit.service import append_event
from app.core.db import SessionLocal

logger = logging.getLogger(__name__)


def record(
    event: str,
    actor: str | None = None,
    target: str | None = None,
    result: str = "success",
    details: dict[str, Any] | None = None,
) -> None:
    """Enregistre un événement dans audit_log via append_event (sans perte silencieuse)."""
    db = SessionLocal()
    try:
        entry = append_event(
            db,
            actor=actor,
            action=event,
            target=target,
            result=result,
            details=details,
            commit=True,
        )
        logger.info("AUDIT: action=%s actor=%s result=%s id=%s", entry.action, entry.actor, entry.result, entry.id)
    finally:
        db.close()

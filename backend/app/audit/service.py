# backend/app/audit/service.py
"""Service d'ajout sérialisé et chaîné au journal d'audit."""

import threading
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.audit.chain import GENESIS_HASH, build_entry_fields, canonical_serialize, compute_hash
from app.audit.events import AuditEvent
from app.audit.models import AuditLog
from app.audit.sanitize import sanitize_details

VALID_RESULTS = frozenset({"success", "failure", "denied"})

# Verrou mono-processus : pour plusieurs workers, utiliser une séquence/verrou distribué (V2).
_audit_lock = threading.Lock()


def append_event(
    session: Session,
    *,
    actor: str | None,
    action: AuditEvent | str,
    target: str | None = None,
    result: str = "success",
    details: dict[str, Any] | None = None,
    commit: bool = False,
) -> AuditLog:
    """Ajoute une entrée chaînée dans audit_log. Lève une exception visible en cas d'erreur."""
    try:
        event = action if isinstance(action, AuditEvent) else AuditEvent(action)
    except ValueError as exc:
        raise ValueError(f"Action d'audit inconnue : {action!r}") from exc

    if result not in VALID_RESULTS:
        raise ValueError(f"Résultat d'audit invalide : {result!r}")

    cleaned_details = sanitize_details(details)
    details_json = canonical_serialize(cleaned_details)

    with _audit_lock:
        last_entry = session.query(AuditLog).order_by(AuditLog.id.desc()).first()
        prev_hash = last_entry.hash if last_entry is not None else GENESIS_HASH

        ts = datetime.now(timezone.utc).isoformat()
        entry_fields = build_entry_fields(
            ts=ts,
            actor=actor,
            action=event.value,
            target=target,
            result=result,
            details=details_json,
        )
        entry_hash = compute_hash(entry_fields, prev_hash)

        entry = AuditLog(
            ts=ts,
            actor=actor,
            action=event.value,
            target=target,
            result=result,
            details=details_json,
            prev_hash=prev_hash,
            hash=entry_hash,
        )
        session.add(entry)
        session.flush()
        if commit:
            session.commit()
        return entry

# backend/app/api/routes/audit.py
"""Routes API d'audit réservées au rôle AUDITOR."""

import json

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session

from app.api.schemas.audit import AuditEntryOut, AuditListResponse, AuditVerifyResponse
from app.audit.events import AuditEvent
from app.audit.models import AuditLog
from app.audit.service import append_event
from app.audit.verify import verify_chain
from app.core.db import get_session
from app.security.deps import require_role
from app.storage.models import Operator

router = APIRouter(prefix="/audit", tags=["audit"])

ALLOWED_QUERY_PARAMS = frozenset({"limit", "offset", "action", "actor", "from", "to"})


def _parse_details(raw: str) -> dict:
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else {}
    except (TypeError, ValueError):
        return {}


@router.get("", response_model=AuditListResponse)
def list_audit_entries(
    request: Request,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    action: str | None = Query(default=None),
    actor: str | None = Query(default=None),
    from_ts: str | None = Query(default=None, alias="from"),
    to_ts: str | None = Query(default=None, alias="to"),
    db: Session = Depends(get_session),
    _operator: Operator = Depends(require_role("read_audit")),
):
    """Liste paginée et filtrée du journal d'audit (lecture seule)."""
    unknown = set(request.query_params.keys()) - ALLOWED_QUERY_PARAMS
    if unknown:
        raise HTTPException(
            status_code=422,
            detail=f"Paramètres de requête non autorisés : {sorted(unknown)}",
        )

    query = db.query(AuditLog)
    if action:
        query = query.filter(AuditLog.action == action)
    if actor:
        query = query.filter(AuditLog.actor == actor)
    if from_ts:
        query = query.filter(AuditLog.ts >= from_ts)
    if to_ts:
        query = query.filter(AuditLog.ts <= to_ts)

    total = query.count()
    rows = query.order_by(AuditLog.id.desc()).offset(offset).limit(limit).all()

    items = [
        AuditEntryOut(
            id=row.id,
            ts=row.ts,
            actor=row.actor,
            action=row.action,
            target=row.target,
            result=row.result,
            details=_parse_details(row.details),
            prev_hash=row.prev_hash,
            hash=row.hash,
        )
        for row in rows
    ]
    return AuditListResponse(items=items, total=total, limit=limit, offset=offset)


@router.get("/verify", response_model=AuditVerifyResponse)
def verify_audit_chain(
    db: Session = Depends(get_session),
    operator: Operator = Depends(require_role("read_audit")),
):
    """Vérifie l'intégrité complète de la chaîne et journalise AUDIT_VERIFIED."""
    report = verify_chain(db)
    append_event(
        db,
        actor=operator.id,
        action=AuditEvent.AUDIT_VERIFIED,
        result="success" if report.ok else "failure",
        details={
            "checked": report.checked,
            "first_bad_id": report.first_bad_id,
            "reason_code": report.reason,
        },
        commit=True,
    )
    return AuditVerifyResponse(
        ok=report.ok,
        checked=report.checked,
        first_bad_id=report.first_bad_id,
        reason=report.reason,
    )

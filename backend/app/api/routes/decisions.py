"""Validation humaine d'une décision (jamais d'accès ou d'identification automatique)."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.schemas.matching import ValidateRequest, ValidateResponse
from app.core.audit_port import record
from app.core.db import get_session
from app.security.deps import require_challenge, require_role
from app.services import decisions as decision_store
from app.storage.models import Decision, Operator

router = APIRouter(prefix="/decisions", tags=["decisions"])


@router.post("/{decision_id}/validate", response_model=ValidateResponse)
def validate_decision(
    decision_id: str,
    body: ValidateRequest,
    db: Session = Depends(get_session),
    operator: Operator = Depends(require_role("validate_decision")),
    _challenge: bool = Depends(require_challenge),
):
    row = db.get(Decision, decision_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Décision introuvable.")
    if row.outcome is not None:
        raise HTTPException(status_code=409, detail="Décision déjà validée.")
    if not decision_store.is_intact(row):
        # Signature HMAC de la décision invalide : événement SIGNATURE_INVALID du catalogue d'audit.
        record("SIGNATURE_INVALID", actor=operator.id, target=decision_id, result="failure",
               details={"reason": "decision_integrity"})
        raise HTTPException(status_code=409, detail="Décision invalide (intégrité non vérifiée).")

    decision_store.validate(db, row, body.decision, operator.id)
    record("DECISION_VALIDATED", actor=operator.id, target=decision_id,
           details={"status": body.decision, "zone": row.zone, "reason": (body.comment or "")[:200]})
    return ValidateResponse(decision_id=row.id, outcome=body.decision)

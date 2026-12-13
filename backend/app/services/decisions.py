"""Enregistrement signé des décisions et validation humaine."""

import json
import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.orm import Session

from app.core.keys import get_keys
from app.decision import sign_decision, verify_decision
from app.storage.models import Decision

OUTCOMES = ("CONFIRMED", "REJECTED")


def _payload(row_id: str, query_id: str, kind: str, operator_id: str, candidates: Any,
             fused_scores: Any, zone: str) -> dict[str, Any]:
    return {
        "id": row_id,
        "query_id": query_id,
        "kind": kind,
        "operator_id": operator_id,
        "candidates": candidates,
        "fused_scores": fused_scores,
        "zone": zone,
    }


def save_decision(db: Session, *, kind: str, operator_id: str, candidates: list[dict],
                  fused_scores: list[float], zone: str, query_id: str | None = None) -> Decision:
    """Enregistre la décision avec une signature HMAC (pseudonymes et scores, jamais de gabarit)."""
    row_id, query_id = str(uuid.uuid4()), query_id or str(uuid.uuid4())
    signature = sign_decision(
        _payload(row_id, query_id, kind, operator_id, candidates, fused_scores, zone),
        get_keys().decision_key,
    )
    row = Decision(
        id=row_id,
        query_id=query_id,
        kind=kind,
        operator_id=operator_id,
        candidates=json.dumps(candidates),
        fused_scores=json.dumps(fused_scores),
        zone=zone,
        signature=signature,
    )
    db.add(row)
    db.commit()
    return row


def is_intact(row: Decision) -> bool:
    """La ligne stockée correspond-elle toujours à ce qui a été signé ?"""
    payload = _payload(
        row.id, row.query_id, row.kind, row.operator_id,
        json.loads(row.candidates), json.loads(row.fused_scores), row.zone,
    )
    return verify_decision(payload, row.signature or "", get_keys().decision_key)


def validate(db: Session, row: Decision, outcome: str, operator_id: str) -> Decision:
    row.outcome = outcome
    row.validated_by = operator_id
    row.validated_at = datetime.now(UTC)
    db.commit()
    return row

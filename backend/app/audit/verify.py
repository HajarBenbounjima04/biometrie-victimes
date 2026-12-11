# backend/app/audit/verify.py
"""Vérificateur d'intégrité de la chaîne de hachage du journal d'audit."""

from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.audit.chain import GENESIS_HASH, build_entry_fields, compute_hash
from app.audit.models import AuditLog


@dataclass(frozen=True)
class VerifyReport:
    """Résultat de vérification de la chaîne d'audit."""

    ok: bool
    checked: int
    first_bad_id: int | None = None
    reason: str | None = None


def verify_chain(session: Session) -> VerifyReport:
    """Parcourt audit_log dans l'ordre et s'arrête à la première rupture détectée."""
    rows = session.query(AuditLog).order_by(AuditLog.id.asc()).all()
    if not rows:
        return VerifyReport(ok=True, checked=0)

    expected_prev = GENESIS_HASH
    prev_id = 0

    for idx, row in enumerate(rows):
        if row.id != prev_id + 1:
            return VerifyReport(
                ok=False,
                checked=idx,
                first_bad_id=row.id,
                reason="gap",
            )

        if row.prev_hash != expected_prev:
            return VerifyReport(
                ok=False,
                checked=idx,
                first_bad_id=row.id,
                reason="prev_mismatch",
            )

        fields = build_entry_fields(
            ts=row.ts,
            actor=row.actor,
            action=row.action,
            target=row.target,
            result=row.result,
            details=row.details,
        )
        expected_hash = compute_hash(fields, row.prev_hash)
        if row.hash != expected_hash:
            return VerifyReport(
                ok=False,
                checked=idx,
                first_bad_id=row.id,
                reason="hash_mismatch",
            )

        expected_prev = row.hash
        prev_id = row.id

    return VerifyReport(ok=True, checked=len(rows))

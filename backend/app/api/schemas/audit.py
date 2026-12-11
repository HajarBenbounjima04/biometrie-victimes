# backend/app/api/schemas/audit.py
"""Schémas Pydantic pour les routes de consultation et vérification d'audit."""

from typing import Any

from pydantic import BaseModel, ConfigDict


class AuditEntryOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: int
    ts: str
    actor: str | None = None
    action: str
    target: str | None = None
    result: str
    details: dict[str, Any]
    prev_hash: str
    hash: str


class AuditListResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[AuditEntryOut]
    total: int
    limit: int
    offset: int


class AuditVerifyResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ok: bool
    checked: int
    first_bad_id: int | None = None
    reason: str | None = None

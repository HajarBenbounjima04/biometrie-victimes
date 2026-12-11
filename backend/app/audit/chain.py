# backend/app/audit/chain.py
"""Sérialisation canonique et calcul de la chaîne de hachage SHA-256."""

import hashlib
import json
from typing import Any

GENESIS_HASH = "0" * 64


def canonical_serialize(data: dict[str, Any]) -> str:
    """Sérialise un dictionnaire en JSON canonique UTF-8 (clés triées, sans espaces)."""
    return json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def build_entry_fields(
    *,
    ts: str,
    actor: str | None,
    action: str,
    target: str | None,
    result: str,
    details: str,
) -> dict[str, Any]:
    """Construit le dictionnaire canonique des champs couverts par le hachage."""
    return {
        "ts": ts,
        "actor": actor,
        "action": action,
        "target": target,
        "result": result,
        "details": details,
    }


def compute_hash(entry_fields: dict[str, Any], prev_hash: str) -> str:
    """Calcule SHA-256(canonique(entry_fields) || prev_hash) en hexadécimal."""
    payload = canonical_serialize(entry_fields).encode("utf-8") + prev_hash.encode("utf-8")
    return hashlib.sha256(payload).hexdigest()

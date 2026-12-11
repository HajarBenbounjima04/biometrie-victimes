"""Canonical HMAC signatures for decision payloads."""

import hashlib
import hmac
import json
import math
from typing import Any


def _validate_json_value(value: Any, active_ids: set[int]) -> None:
    if isinstance(value, dict):
        object_id = id(value)
        if object_id in active_ids:
            raise ValueError("decision payload must not contain circular references")
        active_ids.add(object_id)
        try:
            for key, item in value.items():
                if not isinstance(key, str):
                    raise TypeError("decision payload object keys must be strings")
                _validate_json_value(item, active_ids)
        finally:
            active_ids.remove(object_id)
    elif isinstance(value, list):
        object_id = id(value)
        if object_id in active_ids:
            raise ValueError("decision payload must not contain circular references")
        active_ids.add(object_id)
        try:
            for item in value:
                _validate_json_value(item, active_ids)
        finally:
            active_ids.remove(object_id)
    elif value is None or isinstance(value, (str, bool, int)):
        return
    elif isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("decision payload numbers must be finite")
    else:
        raise TypeError("decision payload must contain only JSON-compatible values")


def _canonical_json(payload: dict[str, Any]) -> bytes:
    if not isinstance(payload, dict):
        raise TypeError("decision payload must be a dictionary")
    _validate_json_value(payload, set())
    canonical = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )
    return canonical.encode("utf-8")


def _validate_key(key: bytes) -> None:
    if not isinstance(key, bytes):
        raise TypeError("decision HMAC key must be bytes")
    if not key:
        raise ValueError("decision HMAC key must not be empty")


def sign_decision(payload: dict[str, Any], key: bytes) -> str:
    """Return an HMAC-SHA256 hex signature using the caller's dedicated key."""
    _validate_key(key)
    message = _canonical_json(payload)
    return hmac.new(key, message, hashlib.sha256).hexdigest()


def verify_decision(payload: dict[str, Any], signature: str, key: bytes) -> bool:
    """Verify a decision signature using constant-time digest comparison."""
    _validate_key(key)
    if not isinstance(signature, str):
        return False
    expected_signature = sign_decision(payload, key)
    return hmac.compare_digest(expected_signature, signature)

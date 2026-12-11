# backend/app/audit/sanitize.py
"""Nettoyage par liste blanche des métadonnées d'audit (aucun secret ni donnée biométrique)."""

from typing import Any

MAX_VALUE_LENGTH = 200

FORBIDDEN_KEY_FRAGMENTS = (
    "template",
    "embedding",
    "image",
    "password",
    "token",
    "secret",
    "signature",
    "minutiae",
)

ALLOWED_DETAIL_KEYS = frozenset(
    {
        "mode",
        "zone",
        "count",
        "thresholds_version",
        "reason_code",
        "reason",
        "status",
        "role",
        "query_id",
        "method",
        "code",
        "detail",
        "version",
        "jti",
        "nonce",
        "checked",
        "first_bad_id",
    }
)


def _is_forbidden_key(key: str) -> bool:
    lowered = key.lower()
    return any(fragment in lowered for fragment in FORBIDDEN_KEY_FRAGMENTS)


def _sanitize_value(value: Any) -> str | int | float | bool | None:
    if value is None or isinstance(value, (bool, int)):
        return value
    if isinstance(value, float):
        return round(value, 4)
    text = value if isinstance(value, str) else str(value)
    return text[:MAX_VALUE_LENGTH]


def sanitize_details(details: dict[str, Any] | None) -> dict[str, Any]:
    """Filtre les détails par liste blanche et tronque les valeurs à 200 caractères."""
    if not details:
        return {}

    cleaned: dict[str, Any] = {}
    for key, value in details.items():
        if not isinstance(key, str):
            continue
        if _is_forbidden_key(key) or key not in ALLOWED_DETAIL_KEYS:
            continue
        cleaned[key] = _sanitize_value(value)
    return cleaned

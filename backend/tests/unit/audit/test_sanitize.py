# backend/tests/unit/audit/test_sanitize.py
"""Tests unitaires pour le nettoyage par liste blanche des détails d'audit."""

from app.audit.sanitize import MAX_VALUE_LENGTH, sanitize_details


def test_sanitize_none_returns_empty_dict():
    assert sanitize_details(None) == {}
    assert sanitize_details({}) == {}


def test_sanitize_strips_forbidden_and_unknown_keys():
    raw = {
        "mode": "multimodal",
        "zone": "ACCEPT",
        "face_template": b"secret-bytes",
        "embedding_vector": [0.1, 0.2],
        "raw_image": "base64...",
        "password": "s3cret",
        "access_token": "jwt...",
        "totp_secret": "ABC",
        "ecdsa_signature": "sig",
        "minutiae_list": [1, 2],
        "arbitrary_extra_field": "ignored",
    }
    assert sanitize_details(raw) == {"mode": "multimodal", "zone": "ACCEPT"}


def test_sanitize_truncates_long_strings():
    long_text = "x" * (MAX_VALUE_LENGTH + 50)
    cleaned = sanitize_details({"detail": long_text, "count": 3})
    assert cleaned["count"] == 3
    assert len(cleaned["detail"]) == MAX_VALUE_LENGTH

# backend/tests/unit/audit/test_chain.py
"""Tests unitaires pour la sérialisation canonique et le calcul SHA-256."""

from app.audit.chain import GENESIS_HASH, canonical_serialize, compute_hash


def test_canonical_serialize_is_order_independent():
    a = {"b": 2, "a": 1, "c": "éà"}
    b = {"c": "éà", "a": 1, "b": 2}
    assert canonical_serialize(a) == canonical_serialize(b) == '{"a":1,"b":2,"c":"éà"}'


def test_compute_hash_is_deterministic_and_sensitive():
    fields1 = {
        "ts": "2026-12-09T21:55:00+00:00",
        "actor": "op-1",
        "action": "LOGIN_SUCCESS",
        "target": None,
        "result": "success",
        "details": "{}",
    }
    fields2 = dict(reversed(list(fields1.items())))

    h1 = compute_hash(fields1, GENESIS_HASH)
    h2 = compute_hash(fields2, GENESIS_HASH)
    assert h1 == h2
    assert len(h1) == 64

    modified = dict(fields1, result="failure")
    assert compute_hash(modified, GENESIS_HASH) != h1
    assert compute_hash(fields1, "1" * 64) != h1

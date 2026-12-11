import secrets

import pytest

from app.decision import sign_decision, verify_decision


@pytest.fixture
def key():
    return secrets.token_bytes(32)


def test_sign_decision_is_stable_and_returns_sha256_hex(key):
    payload = {"score": 0.82, "zone": "ACCEPT", "metadata": {"version": "v1"}}

    signature = sign_decision(payload, key)

    assert signature == sign_decision(payload, key)
    assert len(signature) == 64
    assert verify_decision(payload, signature, key) is True


def test_signature_is_independent_of_mapping_insertion_order(key):
    first = {"zone": "REVIEW", "score": 0.6, "details": {"b": 2, "a": 1}}
    reordered = {"details": {"a": 1, "b": 2}, "score": 0.6, "zone": "REVIEW"}

    assert sign_decision(first, key) == sign_decision(reordered, key)


def test_verify_decision_rejects_modified_payload(key):
    payload = {"score": 0.82, "zone": "ACCEPT"}
    signature = sign_decision(payload, key)

    assert verify_decision({"score": 0.2, "zone": "ACCEPT"}, signature, key) is False


def test_verify_decision_rejects_wrong_key(key):
    payload = {"score": 0.82, "zone": "ACCEPT"}
    signature = sign_decision(payload, key)

    assert verify_decision(payload, signature, secrets.token_bytes(32)) is False


@pytest.mark.parametrize("signature", ["", "invalid", None])
def test_verify_decision_rejects_malformed_signature(key, signature):
    assert verify_decision({"score": 0.5}, signature, key) is False


def test_sign_decision_rejects_empty_key():
    with pytest.raises(ValueError, match="must not be empty"):
        sign_decision({"score": 0.5}, b"")


def test_sign_decision_rejects_non_json_payload_values(key):
    with pytest.raises(TypeError, match="JSON-compatible"):
        sign_decision({"score": object()}, key)


def test_sign_decision_rejects_non_finite_numbers(key):
    with pytest.raises(ValueError, match="must be finite"):
        sign_decision({"score": float("nan")}, key)


def test_sign_decision_rejects_non_string_object_keys(key):
    with pytest.raises(TypeError, match="keys must be strings"):
        sign_decision({"metadata": {1: "not-json-key"}}, key)

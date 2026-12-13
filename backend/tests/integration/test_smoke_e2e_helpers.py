import base64
import importlib.util
import sys
from pathlib import Path

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec, utils

SCRIPT_PATH = Path(__file__).resolve().parents[3] / "scripts" / "smoke_e2e.py"
SPEC = importlib.util.spec_from_file_location("smoke_e2e", SCRIPT_PATH)
assert SPEC is not None and SPEC.loader is not None
smoke_e2e = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = smoke_e2e
SPEC.loader.exec_module(smoke_e2e)


def test_signature_uses_webcrypto_raw_p1363_bytes():
    private_key = ec.generate_private_key(ec.SECP256R1())
    nonce = "n-123"
    timestamp = "1765329600"
    method = "post"
    path = "/subjects/"

    signature = smoke_e2e.sign_challenge(private_key, nonce, timestamp, method, path)
    raw_signature = base64.urlsafe_b64decode(signature + "==")

    assert "=" not in signature
    assert len(raw_signature) == 64
    der_signature = utils.encode_dss_signature(
        int.from_bytes(raw_signature[:32], "big"),
        int.from_bytes(raw_signature[32:], "big"),
    )
    message = smoke_e2e.build_challenge_message(nonce, timestamp, method, path)
    private_key.public_key().verify(
        der_signature,
        message.encode("utf-8"),
        ec.ECDSA(hashes.SHA256()),
    )


def test_challenge_message_matches_backend_canonical_path():
    assert (
        smoke_e2e.build_challenge_message("nonce", "123", "post", "subjects/")
        == "nonce|123|POST|/subjects/"
    )

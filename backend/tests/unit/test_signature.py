import base64

import pytest
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, utils

from app.security.challenge import verify_signature


@pytest.fixture
def keypair():
    private_key = ec.generate_private_key(ec.SECP256R1())
    public_key = private_key.public_key()
    pub_b64 = base64.b64encode(public_key.public_bytes(
        encoding=serialization.Encoding.DER,
        format=serialization.PublicFormat.SubjectPublicKeyInfo
    )).decode()
    return private_key, pub_b64

def sign_p1363(private_key, message: str) -> str:
    """Simule une signature WebCrypto (P1363)."""
    der_sig = private_key.sign(message.encode('utf-8'), ec.ECDSA(hashes.SHA256()))
    r, s = utils.decode_dss_signature(der_sig)
    p1363 = r.to_bytes(32, 'big') + s.to_bytes(32, 'big')
    # WebCrypto renvoie du base64url
    return base64.urlsafe_b64encode(p1363).decode().rstrip("=")

def test_valid_signature(keypair):
    private_key, pub_b64 = keypair
    message = "nonce123|1700000000|POST|/verify"
    signature = sign_p1363(private_key, message)
    
    assert verify_signature(pub_b64, message, signature) is True

def test_wrong_message_fails(keypair):
    private_key, pub_b64 = keypair
    signature = sign_p1363(private_key, "message original")
    
    assert verify_signature(pub_b64, "message modifié", signature) is False

def test_wrong_key_fails(keypair):
    _, pub_b64 = keypair
    # On signe avec une autre clé
    other_key = ec.generate_private_key(ec.SECP256R1())
    signature = sign_p1363(other_key, "message")
    
    assert verify_signature(pub_b64, "message", signature) is False

def test_invalid_signature_length(keypair):
    _, pub_b64 = keypair
    # Une signature trop courte
    assert verify_signature(pub_b64, "message", "short_signature") is False
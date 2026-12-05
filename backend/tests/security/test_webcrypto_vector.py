import base64
import time

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, utils

from app.security.challenge import verify_signature


def test_webcrypto_compatibility():
    """
    Simule ce que produit WebCrypto dans le navigateur :
    - Clé SPKI DER base64
    - Message signé
    - Signature P1363 (r||s) encodée en base64url sans padding
    """
    # 1. Génération d'une clé (côté client)
    private_key = ec.generate_private_key(ec.SECP256R1())
    public_key = private_key.public_key()
    
    # Encodage SPKI DER (ce que WebCrypto exporte)
    pub_der = public_key.public_bytes(
        encoding=serialization.Encoding.DER,
        format=serialization.PublicFormat.SubjectPublicKeyInfo
    )
    pub_b64 = base64.b64encode(pub_der).decode("utf-8")
    
    # 2. Signature d'un message (côté client)
    nonce = "test-nonce-123"
    timestamp = str(int(time.time()))
    method = "POST"
    path = "/verify"
    message = f"{nonce}|{timestamp}|{method}|{path}"
    
    # WebCrypto signe avec ECDSA SHA-256
    der_sig = private_key.sign(message.encode("utf-8"), ec.ECDSA(hashes.SHA256()))
    
    # Conversion en P1363 (r||s) comme le fait WebCrypto
    r, s = utils.decode_dss_signature(der_sig)
    p1363 = r.to_bytes(32, "big") + s.to_bytes(32, "big")
    
    # Encodage base64url sans padding (format WebCrypto)
    sig_b64url = base64.urlsafe_b64encode(p1363).decode("utf-8").rstrip("=")
    
    # 3. Vérification (côté serveur)
    assert verify_signature(pub_b64, message, sig_b64url) is True

def test_webcrypto_invalid_signature():
    """Une signature altérée doit être rejetée."""
    private_key = ec.generate_private_key(ec.SECP256R1())
    pub_der = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.DER,
        format=serialization.PublicFormat.SubjectPublicKeyInfo
    )
    pub_b64 = base64.b64encode(pub_der).decode("utf-8")
    
    message = "nonce|ts|POST|/verify"
    der_sig = private_key.sign(message.encode("utf-8"), ec.ECDSA(hashes.SHA256()))
    r, s = utils.decode_dss_signature(der_sig)
    p1363 = r.to_bytes(32, "big") + s.to_bytes(32, "big")
    sig_b64url = base64.urlsafe_b64encode(p1363).decode("utf-8").rstrip("=")
    
    # On modifie le message
    assert verify_signature(pub_b64, "autre message", sig_b64url) is False

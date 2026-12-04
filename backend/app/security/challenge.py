import base64
from cryptography.hazmat.primitives.serialization import load_der_public_key
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi import HTTPException

def validate_ecdsa_pubkey(b64_key: str) -> str:
    """
    Valide une clé publique ECDSA P-256 encodée en base64 (SPKI DER).
    Retourne la clé encodée en base64 si valide, lève une HTTPException sinon.
    """
    try:
        der_bytes = base64.b64decode(b64_key)
        pubkey = load_der_public_key(der_bytes)
    except Exception:
        raise HTTPException(status_code=422, detail="Clé publique base64 invalide.")

    if not isinstance(pubkey, ec.EllipticCurvePublicKey):
        raise HTTPException(status_code=422, detail="La clé doit être une clé elliptique (EC).")

    if not isinstance(pubkey.curve, ec.SECP256R1):
        raise HTTPException(status_code=422, detail="La courbe doit être P-256 (secp256r1).")

    return b64_key

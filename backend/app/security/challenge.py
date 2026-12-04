import base64
import secrets
from datetime import datetime, timezone, timedelta
from cryptography.hazmat.primitives.serialization import load_der_public_key
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi import HTTPException
from sqlalchemy.orm import Session
from app.storage.models import Nonce
from app.core.config import get_settings
from cryptography.hazmat.primitives.asymmetric import ec, utils
from cryptography.hazmat.primitives import hashes
from cryptography.exceptions import InvalidSignature

def validate_ecdsa_pubkey(b64_key: str) -> str:
    """
    Valide une clé publique ECDSA P-256 encodée en base64 (SPKI DER).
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

def issue_nonce(session: Session, operator_id: str) -> str:
    """
    Génère un nonce unique avec TTL.
    Limite à 5 nonces non utilisés par opérateur.
    """
    settings = get_settings()
    now = datetime.now(timezone.utc)
    
    # Purge paresseuse des nonces expirés
    session.query(Nonce).filter(Nonce.expires_at < now).delete()
    session.commit()

    # Vérifier la limite de 5 nonces
    active_nonces = session.query(Nonce).filter(
        Nonce.operator_id == operator_id,
        Nonce.used == False
    ).count()
    
    if active_nonces >= 5:
        raise HTTPException(status_code=429, detail="Trop de nonces actifs. Veuillez attendre l'expiration.")

    # Génération du nonce (128 bits)
    value = secrets.token_urlsafe(16)
    expires_at = now + timedelta(seconds=settings.nonce_ttl_s)
    
    nonce = Nonce(
        value=value,
        operator_id=operator_id,
        expires_at=expires_at,
        used=False
    )
    session.add(nonce)
    session.commit()
    
    return value

def verify_signature(
    pubkey_b64: str, 
    message: str, 
    signature_b64: str
) -> bool:
    """
    Vérifie une signature ECDSA P-256.
    Convertit la signature WebCrypto (P1363 / r||s) en DER pour la lib cryptography.
    """
    try:
        # 1. Décoder la clé publique
        der_key = base64.b64decode(pubkey_b64)
        public_key = load_der_public_key(der_key)

        # 2. Décoder la signature (base64url vers bytes)
        # On gère le padding manquant de base64url
        sig_padding = '=' * (-len(signature_b64) % 4)
        sig_bytes = base64.urlsafe_b64decode(signature_b64 + sig_padding)

        if len(sig_bytes) != 64:
            return False  # Signature P1363 invalide

        # 3. Convertir de P1363 (r||s) vers DER
        r = int.from_bytes(sig_bytes[:32], byteorder='big')
        s = int.from_bytes(sig_bytes[32:], byteorder='big')
        der_signature = utils.encode_dss_signature(r, s)

        # 4. Vérifier la signature
        public_key.verify(
            der_signature,
            message.encode('utf-8'),
            ec.ECDSA(hashes.SHA256())
        )
        return True

    except (InvalidSignature, ValueError, TypeError):
        return False
import base64
import secrets
from datetime import datetime, timezone, timedelta
from cryptography.hazmat.primitives.serialization import load_der_public_key
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi import HTTPException
from sqlalchemy.orm import Session
from app.storage.models import Nonce
from app.core.config import get_settings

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
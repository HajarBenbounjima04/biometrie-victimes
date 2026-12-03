import uuid
from datetime import datetime, timedelta, timezone

import jwt

from app.core.config import get_settings
from app.core.keys import get_keys


def _create_token(payload: dict, token_type: str, expires_delta: timedelta) -> str:
    """Fonction interne pour créer et signer un jeton JWT."""
    jwt_secret = get_keys().jwt_secret
    
    now = datetime.now(timezone.utc)
    full_payload = {
        **payload,
        "type": token_type,
        "iat": now,
        "exp": now + expires_delta,
        "jti": str(uuid.uuid4())
    }
    
    # Signature avec HS256 (HMAC + SHA256)
    return jwt.encode(full_payload, jwt_secret, algorithm="HS256")

def create_pre_token(operator_id: str) -> str:
    """Jeton temporaire après le mot de passe, avant le TOTP."""
    settings = get_settings()
    return _create_token(
        payload={"sub": operator_id, "amr": ["pwd"]},
        token_type="pre",
        expires_delta=timedelta(minutes=settings.pre_token_ttl_min)
    )

def create_access_token(operator_id: str, role: str, amr: list[str] = None, degraded: bool = True) -> str:
    """Jeton d'accès complet pour naviguer sur l'API."""
    settings = get_settings()
    if amr is None:
        amr = ["pwd", "totp"]
        
    return _create_token(
        payload={"sub": operator_id, "role": role, "amr": amr, "degraded": degraded},
        token_type="access",
        expires_delta=timedelta(minutes=settings.access_ttl_min)
    )

def create_refresh_token(operator_id: str) -> str:
    """Jeton pour renouveler la session."""
    settings = get_settings()
    return _create_token(
        payload={"sub": operator_id},
        token_type="refresh",
        expires_delta=timedelta(hours=settings.refresh_ttl_h)
    )

def decode_token(token: str, expected_type: str) -> dict:
    """
    Décode et valide un jeton JWT.
    Lève jwt.InvalidTokenError si invalide, expiré, ou du mauvais type.
    """
    jwt_secret = get_keys().jwt_secret
    
    try:
        # On force l'algorithme à HS256 et on exige les champs standards
        payload = jwt.decode(
            token, 
            jwt_secret, 
            algorithms=["HS256"],
            options={"require": ["exp", "iat", "sub", "jti", "type"]}
        )
    except jwt.PyJWTError as e:
        raise jwt.InvalidTokenError(f"Jeton invalide : {e}")
        
    if payload.get("type") != expected_type:
        raise jwt.InvalidTokenError(f"Type de jeton incorrect. Attendu : {expected_type}")
        
    return payload
def create_pre_token(operator_id: str) -> str:
    """Jeton temporaire après le mot de passe, avant le TOTP."""
    settings = get_settings()
    return _create_token(
        payload={"sub": operator_id, "amr": ["pwd"]},
        token_type="pre",  # nosec B106
        expires_delta=timedelta(minutes=settings.pre_token_ttl_min)
    )

def create_access_token(operator_id: str, role: str, amr: list[str] = None, degraded: bool = True) -> str:
    """Jeton d'accès complet pour naviguer sur l'API."""
    settings = get_settings()
    if amr is None:
        amr = ["pwd", "totp"]
        
    return _create_token(
        payload={"sub": operator_id, "role": role, "amr": amr, "degraded": degraded},
        token_type="access",  # nosec B106
        expires_delta=timedelta(minutes=settings.access_ttl_min)
    )

def create_refresh_token(operator_id: str) -> str:
    """Jeton pour renouveler la session."""
    settings = get_settings()
    return _create_token(
        payload={"sub": operator_id},
        token_type="refresh",  # nosec B106
        expires_delta=timedelta(hours=settings.refresh_ttl_h)
    )
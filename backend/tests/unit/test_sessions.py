import pytest
import jwt
import time
from app.security.sessions import (
    create_pre_token, create_access_token, create_refresh_token, decode_token
)

def test_create_and_decode_access_token():
    token = create_access_token(operator_id="user123", role="ADMIN", degraded=False)
    payload = decode_token(token, expected_type="access")
    
    assert payload["sub"] == "user123"
    assert payload["role"] == "ADMIN"
    assert payload["degraded"] is False
    assert payload["type"] == "access"

def test_wrong_token_type_rejected():
    # On crée un refresh, mais on essaie de l'utiliser comme un access
    token = create_refresh_token(operator_id="user123")
    
    with pytest.raises(jwt.InvalidTokenError, match="Type de jeton incorrect"):
        decode_token(token, expected_type="access")

def test_alg_none_attack_rejected():
    # Un pirate forge un jeton avec alg="none"
    payload = {"sub": "hacker", "type": "access", "exp": time.time() + 3600}
    forged_token = jwt.encode(payload, key="", algorithm="none")
    
    with pytest.raises(jwt.InvalidTokenError):
        decode_token(forged_token, expected_type="access")

def test_tampered_signature_rejected():
    token = create_access_token(operator_id="user123", role="USER")
    # On modifie un caractère dans la signature
    tampered_token = token[:-5] + "abcde"
    
    with pytest.raises(jwt.InvalidTokenError):
        decode_token(tampered_token, expected_type="access")

def test_expired_token_rejected():
    # On crée un jeton déjà expiré (exp dans le passé)
    jwt_secret = __import__('app.core.keys', fromlist=['get_keys']).get_keys().jwt_secret
    payload = {
        "sub": "user123", "type": "access", "jti": "123", 
        "iat": time.time() - 3600, "exp": time.time() - 1800 # Expiré il y a 30 min
    }
    expired_token = jwt.encode(payload, jwt_secret, algorithm="HS256")
    
    with pytest.raises(jwt.InvalidTokenError, match="Jeton invalide"):
        decode_token(expired_token, expected_type="access")

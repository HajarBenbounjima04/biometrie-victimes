import time
from datetime import datetime, timedelta, timezone

import jwt
import pytest
from fastapi.testclient import TestClient

from app.core.db import Base, SessionLocal, engine
from app.core.keys import get_keys
from app.main import app
from app.security.passwords import hash_password
from app.security.sessions import create_access_token
from app.storage.models import Operator, OperatorStatus, RevokedToken, Role

client = TestClient(app)

@pytest.fixture
def db():
    Base.metadata.create_all(bind=engine)
    session = SessionLocal()
    yield session
    session.close()
    Base.metadata.drop_all(bind=engine)

@pytest.fixture
def test_user(db):
    user = Operator(
        username="victim",
        pwd_hash=hash_password("Password123!"),
        totp_secret_enc="fake",
        role=Role.IDENTIFIER,
        status=OperatorStatus.ACTIVE
    )
    db.add(user)
    db.commit()
    return user

def test_alg_none_attack(db, test_user):
    payload = {
        "sub": test_user.id, "type": "access", "role": "ADMIN",
        "exp": time.time() + 3600, "iat": time.time()
    }
    forged_token = jwt.encode(payload, key="", algorithm="none")
    
    # On utilise PATCH (la vraie méthode de la route)
    response = client.patch("/operators/123/status", json={"status": "active"}, 
                            headers={"Authorization": f"Bearer {forged_token}"})
    assert response.status_code == 401

def test_tampered_payload(db, test_user):
    valid_token = create_access_token(test_user.id, test_user.role.value)
    payload = jwt.decode(valid_token, options={"verify_signature": False})
    payload["role"] = "ADMIN"
    tampered_token = jwt.encode(payload, "mauvaise_cle_32_caracteres_pour_eviter_warning", algorithm="HS256")
    
    response = client.post("/operators/", json={"username": "new", "password": "Pwd123456789!", "role": "ADMIN"}, 
                           headers={"Authorization": f"Bearer {tampered_token}"})
    assert response.status_code == 401

def test_expired_token(db, test_user):
    jwt_secret = get_keys().jwt_secret
    payload = {
        "sub": test_user.id, "type": "access", "role": test_user.role.value,
        "iat": time.time() - 3600, "exp": time.time() - 1800, "jti": "fake_jti"
    }
    expired_token = jwt.encode(payload, jwt_secret, algorithm="HS256")
    
    response = client.patch("/operators/123/status", json={"status": "active"}, 
                            headers={"Authorization": f"Bearer {expired_token}"})
    assert response.status_code == 401

def test_revoked_token_rejected(db, test_user):
    token = create_access_token(test_user.id, test_user.role.value)
    payload = jwt.decode(token, options={"verify_signature": False})
    
    # Correction : on utilise datetime, pas un timestamp
    revoked = RevokedToken(jti=payload["jti"], expires_at=datetime.now(timezone.utc) + timedelta(hours=1))
    db.add(revoked)
    db.commit()
    
    response = client.patch("/operators/123/status", json={"status": "active"}, 
                            headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401

def test_suspended_operator_immediate_rejection(db, test_user):
    token = create_access_token(test_user.id, test_user.role.value)
    test_user.status = OperatorStatus.SUSPENDED
    db.commit()
    
    response = client.patch("/operators/123/status", json={"status": "active"}, 
                            headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 403

def test_brute_force_lockout(db, test_user):
    for _ in range(5):
        response = client.post("/auth/login", json={"username": "victim", "password": "WrongPassword!"})
        assert response.status_code == 401
        
    response = client.post("/auth/login", json={"username": "victim", "password": "Password123!"})
    assert response.status_code == 403
    assert "verrouillé" in response.text

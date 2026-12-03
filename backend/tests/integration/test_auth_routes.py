import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.core.db import get_session
from app.storage.models import Operator, Role, OperatorStatus
from app.security.passwords import hash_password
from app.security.totp import generate_totp_secret, encrypt_totp_secret
import pyotp

client = TestClient(app)

@pytest.fixture
def test_operator(db_session):
    secret = generate_totp_secret()
    enc_secret = encrypt_totp_secret(secret)
    
    op = Operator(
        username="testadmin",
        pwd_hash=hash_password("SuperSecret123!"),
        totp_secret_enc=enc_secret,
        role=Role.ADMIN,
        status=OperatorStatus.ACTIVE
    )
    db_session.add(op)
    db_session.commit()
    return op, secret

def test_full_login_flow(test_operator):
    op, totp_secret = test_operator
    
    # 1. Login (mot de passe)
    res = client.post("/auth/login", json={"username": "testadmin", "password": "SuperSecret123!"})
    assert res.status_code == 200
    pre_token = res.json()["pre_token"]
    
    # 2. TOTP
    code = pyotp.TOTP(totp_secret).now()
    res = client.post("/auth/totp", json={"pre_token": pre_token, "code": code})
    assert res.status_code == 200
    tokens = res.json()
    assert "access_token" in tokens
    assert "refresh_token" in tokens

def test_wrong_password(test_operator):
    res = client.post("/auth/login", json={"username": "testadmin", "password": "WrongPassword"})
    assert res.status_code == 401

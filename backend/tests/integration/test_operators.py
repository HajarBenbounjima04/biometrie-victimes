import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.storage.models import Operator, Role, OperatorStatus
from app.security.passwords import hash_password
from app.security.sessions import create_access_token
from app.core.db import SessionLocal, Base, engine
from app.core.config import get_settings

client = TestClient(app)

@pytest.fixture
def admin_headers():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    
    admin = Operator(
        username="admin_test_ops",
        pwd_hash=hash_password("SuperSecret123!"),
        totp_secret_enc="fake_enc_secret",
        role=Role.ADMIN,
        status=OperatorStatus.ACTIVE
    )
    db.add(admin)
    db.commit()
    
    token = create_access_token(admin.id, admin.role.value)
    headers = {"Authorization": f"Bearer {token}"}
    
    yield headers, db, admin
    
    db.close()
    Base.metadata.drop_all(bind=engine)

def test_create_operator_success(admin_headers, monkeypatch):
    headers, db, admin = admin_headers
    
    # On force l'environnement de test POUR CE TEST
    monkeypatch.setattr(get_settings(), "env", "test")
    monkeypatch.setattr(get_settings(), "challenge_stub", True)
    
    payload = {
        "username": "new_enroller",
        "password": "ValidPassword123!",
        "role": "ENROLLER"
    }
    res = client.post("/operators/", json=payload, headers=headers)
    assert res.status_code == 201

def test_create_operator_duplicate(admin_headers, monkeypatch):
    headers, db, admin = admin_headers
    
    # On force l'environnement de test POUR CE TEST
    monkeypatch.setattr(get_settings(), "env", "test")
    monkeypatch.setattr(get_settings(), "challenge_stub", True)
    
    payload = {"username": "admin_test_ops", "password": "ValidPassword123!", "role": "AUDITOR"}
    res = client.post("/operators/", json=payload, headers=headers)
    assert res.status_code == 400
    
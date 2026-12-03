import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.storage.models import Operator, Role, OperatorStatus
from app.security.passwords import hash_password
from app.security.sessions import create_access_token
from app.core.db import SessionLocal, Base, engine

client = TestClient(app)

@pytest.fixture
def admin_headers(db_session):
    admin = Operator(
        username="admin_test_ops",
        pwd_hash=hash_password("SuperSecret123!"),
        totp_secret_enc="fake_enc_secret",
        role=Role.ADMIN,
        status=OperatorStatus.ACTIVE
    )
    db_session.add(admin)
    db_session.commit()
    
    # On forge un jeton valide pour le test (sans passer par le login)
    token = create_access_token(admin.id, admin.role.value)
    return {"Authorization": f"Bearer {token}"}

def test_create_operator_success(admin_headers):
    payload = {
        "username": "new_enroller",
        "password": "ValidPassword123!",
        "role": "ENROLLER"
    }
    res = client.post("/operators/", json=payload, headers=admin_headers)
    assert res.status_code == 201
    data = res.json()
    assert data["username"] == "new_enroller"
    assert "totp_secret" in data

def test_create_operator_duplicate(admin_headers):
    payload = {"username": "admin_test_ops", "password": "ValidPassword123!", "role": "AUDITOR"}
    res = client.post("/operators/", json=payload, headers=admin_headers)
    assert res.status_code == 400

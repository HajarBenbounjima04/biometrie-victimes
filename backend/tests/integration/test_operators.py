import pytest
from app.core.db import Base, SessionLocal, engine
from app.main import app
from app.security.deps import require_challenge
from app.security.passwords import hash_password
from app.security.sessions import create_access_token
from app.storage.models import Operator, OperatorStatus, Role
from fastapi.testclient import TestClient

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
    
    # On surcharge la dépendance (méthode infaillible)
    app.dependency_overrides[require_challenge] = lambda: True
    
    yield headers
    
    app.dependency_overrides.clear()
    db.close()
    Base.metadata.drop_all(bind=engine)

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


def test_list_operators_returns_only_public_summary_fields(admin_headers):
    res = client.get("/operators/", headers=admin_headers)

    assert res.status_code == 200
    assert len(res.json()) == 1
    assert set(res.json()[0]) == {"id", "username", "role", "status"}
    assert res.json()[0]["username"] == "admin_test_ops"
    
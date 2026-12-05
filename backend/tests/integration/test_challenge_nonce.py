import pytest
from fastapi.testclient import TestClient

from app.core.db import Base, SessionLocal, engine
from app.main import app
from app.security.passwords import hash_password
from app.security.sessions import create_access_token
from app.storage.models import Operator, OperatorStatus, Role

client = TestClient(app)

@pytest.fixture
def setup_db():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    yield db
    db.close()
    Base.metadata.drop_all(bind=engine)

@pytest.fixture
def operator_headers(setup_db):
    op = Operator(
        username="op_nonce",
        pwd_hash=hash_password("Password123!"),
        totp_secret_enc="fake",
        role=Role.IDENTIFIER,
        status=OperatorStatus.ACTIVE
    )
    setup_db.add(op)
    setup_db.commit()
    token = create_access_token(op.id, op.role.value)
    return {"Authorization": f"Bearer {token}"}

def test_issue_nonce(operator_headers):
    res = client.get("/auth/challenge", headers=operator_headers)
    assert res.status_code == 200
    assert "nonce" in res.json()

def test_nonce_limit(operator_headers):
    # On demande 5 nonces (limite)
    for _ in range(5):
        res = client.get("/auth/challenge", headers=operator_headers)
        assert res.status_code == 200
        
    # Le 6ème doit être bloqué
    res = client.get("/auth/challenge", headers=operator_headers)
    assert res.status_code == 429
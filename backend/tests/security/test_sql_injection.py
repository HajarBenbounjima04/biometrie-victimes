import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.core.db import SessionLocal, Base, engine
from app.storage.models import Operator, Role, OperatorStatus
from app.security.passwords import hash_password
from app.security.sessions import create_access_token

client = TestClient(app)

@pytest.fixture
def admin_headers(db):
    admin = Operator(
        username="admin_sqli",
        pwd_hash=hash_password("Password123!"),
        totp_secret_enc="fake",
        role=Role.ADMIN,
        status=OperatorStatus.ACTIVE
    )
    db.add(admin)
    db.commit()
    token = create_access_token(admin.id, admin.role.value)
    return {"Authorization": f"Bearer {token}"}

def test_sql_injection_login(db, admin_headers):
    """Tente une injection SQL dans le champ username."""
    payload = {"username": "admin_sqli' OR '1'='1", "password": "WrongPassword!"}
    response = client.post("/auth/login", json=payload)
    
    # Le serveur ne doit PAS se connecter (401) et ne doit pas planter (500)
    assert response.status_code == 401
    assert "internal_error" not in response.text

def test_sql_injection_create_operator(admin_headers, monkeypatch):
    """Tente une injection SQL dans la création d'opérateur."""
    # On désactive le challenge pour tester l'injection
    from app.core.config import get_settings
    monkeypatch.setattr(get_settings(), "env", "test")
    monkeypatch.setattr(get_settings(), "challenge_stub", True)
    
    payload = {
        "username": "new_op'; DROP TABLE operators; --",
        "password": "ValidPassword123!",
        "role": "AUDITOR"
    }
    response = client.post("/operators/", json=payload, headers=admin_headers)
    
    # La requête est acceptée (201) car c'est un nom valide pour SQLAlchemy
    # (il sera échappé), ou rejetée (400), mais pas 500
    assert response.status_code in [201, 400]
    assert "internal_error" not in response.text
    
    # Vérifier que la table existe toujours
    db_check = SessionLocal()
    assert db_check.query(Operator).count() >= 1
    db_check.close()

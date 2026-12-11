import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.core.db import SessionLocal, Base, engine
from app.storage.models import Operator, Role, OperatorStatus
from app.security.passwords import hash_password
from app.security.sessions import create_access_token
from app.core.config import get_settings

client = TestClient(app)

@pytest.fixture
def db():
    Base.metadata.create_all(bind=engine)
    session = SessionLocal()
    yield session
    session.close()
    Base.metadata.drop_all(bind=engine)

@pytest.fixture
def enroller_headers(db, monkeypatch):
    monkeypatch.setattr(get_settings(), "env", "test")
    monkeypatch.setattr(get_settings(), "challenge_stub", True)
    
    op = Operator(
        username="enroller_upload",
        pwd_hash=hash_password("Password123!"),
        totp_secret_enc="fake",
        role=Role.ENROLLER,
        status=OperatorStatus.ACTIVE
    )
    db.add(op)
    db.commit()
    token = create_access_token(op.id, op.role.value)
    return {"Authorization": f"Bearer {token}"}

def test_reject_fake_image(db, enroller_headers):
    """Un fichier texte renommé en .jpg doit être rejeté."""
    fake_content = b"This is not an image, it's a text file."
    files = {"face_image": ("fake.jpg", fake_content, "image/jpeg")}
    data = {"label": "Test"}
    
    response = client.post("/subjects/", files=files, data=data, headers=enroller_headers)
    # On s'attend à une erreur de validation (400, 422) ou une erreur contrôlée (500)
    assert response.status_code in [400, 422, 500]

def test_reject_oversized_file(db, enroller_headers):
    """Un fichier trop volumineux doit être rejeté."""
    huge_content = b"x" * (15 * 1024 * 1024)  # 15 Mo
    files = {"face_image": ("huge.jpg", huge_content, "image/jpeg")}
    data = {"label": "Test"}
    
    response = client.post("/subjects/", files=files, data=data, headers=enroller_headers)
    assert response.status_code in [400, 413, 422]

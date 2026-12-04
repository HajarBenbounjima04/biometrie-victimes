import base64

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec, rsa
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
def admin_headers(setup_db):
    admin = Operator(
        username="admin_pk",
        pwd_hash=hash_password("Password123!"),
        totp_secret_enc="fake",
        role=Role.ADMIN,
        status=OperatorStatus.ACTIVE
    )
    setup_db.add(admin)
    setup_db.commit()
    token = create_access_token(admin.id, admin.role.value)
    return {"Authorization": f"Bearer {token}"}, admin.id

def test_register_valid_p256_key(admin_headers):
    headers, admin_id = admin_headers
    
    # Générer une clé P-256
    private_key = ec.generate_private_key(ec.SECP256R1())
    public_key = private_key.public_key()
    der = public_key.public_bytes(
        encoding=serialization.Encoding.DER,
        format=serialization.PublicFormat.SubjectPublicKeyInfo
    )
    b64 = base64.b64encode(der).decode()

    res = client.post(f"/operators/{admin_id}/pubkey", json={"pubkey_spki_b64": b64}, headers=headers)
    assert res.status_code == 200

def test_register_rsa_key_fails(admin_headers):
    headers, admin_id = admin_headers
    # Générer une clé RSA
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    public_key = private_key.public_key()
    der = public_key.public_bytes(
        encoding=serialization.Encoding.DER,
        format=serialization.PublicFormat.SubjectPublicKeyInfo
    )
    b64 = base64.b64encode(der).decode()

    res = client.post(f"/operators/{admin_id}/pubkey", json={"pubkey_spki_b64": b64}, headers=headers)
    assert res.status_code == 422
    assert "elliptique" in res.text

def test_register_p384_key_fails(admin_headers):
    headers, admin_id = admin_headers
    # Générer une clé P-384 (mauvaise courbe)
    private_key = ec.generate_private_key(ec.SECP384R1())
    public_key = private_key.public_key()
    der = public_key.public_bytes(
        encoding=serialization.Encoding.DER,
        format=serialization.PublicFormat.SubjectPublicKeyInfo
    )
    b64 = base64.b64encode(der).decode()

    res = client.post(f"/operators/{admin_id}/pubkey", json={"pubkey_spki_b64": b64}, headers=headers)
    assert res.status_code == 422
    assert "P-256" in res.text
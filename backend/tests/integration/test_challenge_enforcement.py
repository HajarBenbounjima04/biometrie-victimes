import base64
import time

import pytest
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, utils
from fastapi.testclient import TestClient

from app.core.db import Base, SessionLocal, engine
from app.main import app
from app.security.passwords import hash_password
from app.security.sessions import create_access_token
from app.storage.models import Nonce, Operator, OperatorStatus, Role
from app.core.config import get_settings

client = TestClient(app)

@pytest.fixture
def operator_with_key():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    
    # Génération d'une paire de clés
    private_key = ec.generate_private_key(ec.SECP256R1())
    pub_b64 = base64.b64encode(private_key.public_key().public_bytes(
        encoding=serialization.Encoding.DER,
        format=serialization.PublicFormat.SubjectPublicKeyInfo
    )).decode()
    
    op = Operator(
        username="admin_challenge",
        pwd_hash=hash_password("Password123!"),
        totp_secret_enc="fake",
        role=Role.ADMIN,
        status=OperatorStatus.ACTIVE,
        pubkey=pub_b64
    )
    db.add(op)
    db.commit()
    
    token = create_access_token(op.id, op.role.value)
    headers = {"Authorization": f"Bearer {token}"}
    
    yield db, op.id, private_key, headers
    db.close()
    Base.metadata.drop_all(bind=engine)

def test_route_without_challenge_fails(operator_with_key, monkeypatch):
    db, op_id, _, headers = operator_with_key
    
    # On désactive le stub pour CE test (on veut tester la vraie vérification)
    monkeypatch.setattr(get_settings(), "challenge_stub", False)
    
    # On appelle une route protégée sans en-têtes
    res = client.post("/operators/", json={
        "username": "new_op", "password": "Password123!", "role": "AUDITOR"
    }, headers=headers)
    assert res.status_code == 401
    assert "En-têtes de défi manquants" in res.text

def test_route_with_valid_challenge_succeeds(operator_with_key):
    db, op_id, private_key, headers = operator_with_key
    nonce = "test_nonce_" + str(time.time())
    
    # On crée le nonce en base
    from datetime import datetime, timezone, timedelta
    db.add(Nonce(value=nonce, operator_id=op_id, expires_at=datetime.now(timezone.utc) + timedelta(seconds=60), used=False))
    db.commit()
    
    timestamp = str(int(time.time()))
    method = "POST"
    path = "/operators/"
    message = f"{nonce}|{timestamp}|{method}|{path}"
    
    # Signature
    der_sig = private_key.sign(message.encode('utf-8'), ec.ECDSA(hashes.SHA256()))
    r, s = utils.decode_dss_signature(der_sig)
    p1363 = r.to_bytes(32, 'big') + s.to_bytes(32, 'big')
    signature = base64.urlsafe_b64encode(p1363).decode().rstrip("=")
    
    headers.update({
        "X-Challenge-Nonce": nonce,
        "X-Challenge-Timestamp": timestamp,
        "X-Challenge-Signature": signature
    })
    
    res = client.post("/operators/", json={
        "username": "new_op2", "password": "Password123!", "role": "AUDITOR"
    }, headers=headers)
    assert res.status_code == 201 # Doit réussir
    
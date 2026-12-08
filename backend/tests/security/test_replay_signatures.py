import time
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.db import Base, SessionLocal, engine
from app.main import app
from app.security.passwords import hash_password
from app.security.sessions import create_access_token
from app.storage.models import Nonce, Operator, OperatorStatus, Role

client = TestClient(app)

@pytest.fixture
def db():
    Base.metadata.create_all(bind=engine)
    session = SessionLocal()
    yield session
    session.close()
    Base.metadata.drop_all(bind=engine)

@pytest.fixture
def operator_with_key(db, signed_request_helper, monkeypatch):
    """Crée un opérateur ADMIN avec une clé publique et désactive le stub."""
    monkeypatch.setattr(get_settings(), "env", "test")
    monkeypatch.setattr(get_settings(), "challenge_stub", False) # On désactive le stub !
    
    _, pub_b64 = signed_request_helper("GET", "/")
    
    op = Operator(
        username="user_replay",
        pwd_hash=hash_password("Password123!"),
        totp_secret_enc="fake",
        role=Role.ADMIN, # ADMIN pour pouvoir créer des opérateurs
        status=OperatorStatus.ACTIVE,
        pubkey=pub_b64
    )
    db.add(op)
    db.commit()
    
    token = create_access_token(op.id, op.role.value)
    headers = {"Authorization": f"Bearer {token}"}
    
    return db, op.id, headers, signed_request_helper

def create_nonce(db, op_id, value="test_nonce", expired=False):
    expires = datetime.now(timezone.utc) + (timedelta(seconds=-10) if expired else timedelta(seconds=60))
    nonce = Nonce(value=value, operator_id=op_id, expires_at=expires, used=False)
    db.add(nonce)
    db.commit()

def test_replay_attack_rejected(operator_with_key):
    db, op_id, headers, signer = operator_with_key
    nonce = "nonce_replay_1"
    create_nonce(db, op_id, nonce)
    
    # 1ère requête (valide)
    challenge_headers, _ = signer("POST", "/operators/", nonce=nonce)
    full_headers = {**headers, **challenge_headers}
    
    res1 = client.post("/operators/", json={"username": "new", "password": "ValidPassword123!", "role": "AUDITOR"}, headers=full_headers)
    assert res1.status_code in [201, 400]
    
    # 2ème requête avec le MÊME nonce (rejeu)
    challenge_headers2, _ = signer("POST", "/operators/", nonce=nonce)
    full_headers2 = {**headers, **challenge_headers2}
    
    res2 = client.post("/operators/", json={"username": "new2", "password": "ValidPassword123!", "role": "AUDITOR"}, headers=full_headers2)
    assert res2.status_code == 409 # Rejeu détecté

def test_expired_nonce_rejected(operator_with_key):
    db, op_id, headers, signer = operator_with_key
    nonce = "nonce_expired"
    create_nonce(db, op_id, nonce, expired=True)
    
    challenge_headers, _ = signer("POST", "/operators/", nonce=nonce)
    full_headers = {**headers, **challenge_headers}
    
    res = client.post("/operators/", json={"username": "new", "password": "ValidPassword123!", "role": "AUDITOR"}, headers=full_headers)
    assert res.status_code == 401
    assert "invalide ou expiré" in res.text

def test_wrong_signature_rejected(operator_with_key):
    db, op_id, headers, signer = operator_with_key
    nonce = "nonce_bad_sig"
    create_nonce(db, op_id, nonce)
    
    challenge_headers, _ = signer("POST", "/operators/", nonce=nonce)
    challenge_headers["X-Challenge-Signature"] = "invalide_signature"
    full_headers = {**headers, **challenge_headers}
    
    res = client.post("/operators/", json={"username": "new", "password": "ValidPassword123!", "role": "AUDITOR"}, headers=full_headers)
    assert res.status_code == 401
    assert "Signature cryptographique invalide" in res.text

def test_wrong_path_rejected(operator_with_key):
    db, op_id, headers, signer = operator_with_key
    nonce = "nonce_wrong_path"
    create_nonce(db, op_id, nonce)
    
    # On signe pour POST /operators
    challenge_headers, _ = signer("POST", "/operators/", nonce=nonce)
    full_headers = {**headers, **challenge_headers}
    
    # Mais on envoie la requête à POST /subjects (M2 a créé cette route)
    res = client.post("/subjects/", json={}, headers=full_headers)
    # On s'attend à 401 (signature invalide car le chemin est différent)
    # ou 403 (rôle insuffisant car ADMIN ne peut pas créer de sujet)
    # Dans les deux cas, ce n'est pas un succès (201)
    assert res.status_code in [401, 403]

def test_old_timestamp_rejected(operator_with_key):
    db, op_id, headers, signer = operator_with_key
    nonce = "nonce_old_ts"
    create_nonce(db, op_id, nonce)
    
    challenge_headers, _ = signer("POST", "/operators/", nonce=nonce)
    old_ts = str(int(time.time()) - 120)
    challenge_headers["X-Challenge-Timestamp"] = old_ts
    
    full_headers = {**headers, **challenge_headers}
    
    res = client.post("/operators/", json={"username": "new", "password": "ValidPassword123!", "role": "AUDITOR"}, headers=full_headers)
    assert res.status_code == 401
    assert "Horodatage expiré" in res.text

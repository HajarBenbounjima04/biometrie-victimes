import threading
from datetime import datetime, timedelta, timezone

import pytest
from fastapi import HTTPException

from app.core.db import Base, SessionLocal, engine
from app.security.passwords import hash_password
from app.security.replay import consume_nonce
from app.storage.models import Nonce, Operator, OperatorStatus, Role


@pytest.fixture
def db():
    Base.metadata.create_all(bind=engine)
    session = SessionLocal()
    
    op = Operator(
        username="replay_test",
        pwd_hash=hash_password("Password123!"),
        totp_secret_enc="fake",
        role=Role.IDENTIFIER,
        status=OperatorStatus.ACTIVE
    )
    session.add(op)
    session.commit()
    
    yield session, op.id
    session.close()
    Base.metadata.drop_all(bind=engine)

def create_nonce(session, op_id, value="test_nonce", used=False, expired=False):
    expires = datetime.now(timezone.utc) + (timedelta(seconds=-10) if expired else timedelta(seconds=60))
    nonce = Nonce(value=value, operator_id=op_id, expires_at=expires, used=used)
    session.add(nonce)
    session.commit()

def test_consume_valid_nonce(db):
    session, op_id = db
    create_nonce(session, op_id, "valid_nonce")
    
    assert consume_nonce(session, op_id, "valid_nonce") is True

def test_consume_already_used_nonce(db):
    session, op_id = db
    create_nonce(session, op_id, "used_nonce", used=True)
    
    with pytest.raises(HTTPException) as exc:
        consume_nonce(session, op_id, "used_nonce")
    assert exc.value.status_code == 409

def test_consume_expired_nonce(db):
    session, op_id = db
    create_nonce(session, op_id, "expired_nonce", expired=True)
    
    with pytest.raises(HTTPException) as exc:
        consume_nonce(session, op_id, "expired_nonce")
    assert exc.value.status_code == 401

def test_concurrent_nonce_consumption(db):
    session, op_id = db
    create_nonce(session, op_id, "race_nonce")
    
    results = []
    def try_consume():
        # Chaque thread ouvre sa propre session
        local_session = SessionLocal()
        try:
            consume_nonce(local_session, op_id, "race_nonce")
            results.append(True)
        except HTTPException:
            results.append(False)
        finally:
            local_session.close()

    # On lance 5 threads en même temps
    threads = [threading.Thread(target=try_consume) for _ in range(5)]
    
    for t in threads: 
        t.start()
    for t in threads: 
        t.join()

    # Exactement un seul thread doit avoir réussi
    assert results.count(True) == 1
    assert results.count(False) == 4

import pytest
from datetime import datetime, timezone, timedelta
from sqlalchemy.exc import IntegrityError
from app.core.db import Base, engine, SessionLocal
from app.storage.models import Operator, Subject, Role, OperatorStatus, SubjectStatus

@pytest.fixture(scope="module")
def setup_db():
    # Création des tables en mémoire ou sur disque pour le test
    Base.metadata.create_all(bind=engine)
    yield
    # Nettoyage (optionnel, on peut laisser la DB de test)
    Base.metadata.drop_all(bind=engine)

def test_create_operator(setup_db):
    session = SessionLocal()
    
    op = Operator(
        username="admin_test",
        pwd_hash="fake_hash",
        totp_secret_enc="fake_totp",
        role=Role.ADMIN,
        status=OperatorStatus.ACTIVE
    )
    session.add(op)
    session.commit()
    
    assert op.id is not None
    assert op.username == "admin_test"
    assert op.role == Role.ADMIN
    
    session.close()

def test_username_uniqueness(setup_db):
    session = SessionLocal()
    
    op1 = Operator(username="doublon", pwd_hash="h", totp_secret_enc="t", role=Role.ADMIN)
    session.add(op1)
    session.commit()
    
    op2 = Operator(username="doublon", pwd_hash="h2", totp_secret_enc="t2", role=Role.AUDITOR)
    session.add(op2)
    
    with pytest.raises(IntegrityError):
        session.commit()
        
    session.rollback()
    session.close()

def test_foreign_key_constraint(setup_db):
    session = SessionLocal()
    
    # On tente de créer un sujet avec un créateur inexistant
    subject = Subject(
        pseudonym="P-123",
        created_by="ID_INEXISTANT"
    )
    session.add(subject)
    
    with pytest.raises(IntegrityError):
        session.commit()
        
    session.rollback()
    session.close()
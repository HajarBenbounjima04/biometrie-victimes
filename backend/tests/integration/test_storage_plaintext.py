import os
import tempfile
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.storage.models import Base, Operator, Role, OperatorStatus, Modality
from app.storage.repository import create_subject, add_template
from app.security.passwords import hash_password



def test_database_contains_no_plaintext_templates():

    db_fd, db_path = tempfile.mkstemp(suffix=".db")
    engine = create_engine(f"sqlite:///{db_path}")
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(bind=engine)
    session = SessionLocal()


    op = Operator(
        username="admin_plain",
        pwd_hash=hash_password("Password123!"),
        totp_secret_enc="fake",
        role=Role.ADMIN,
        status=OperatorStatus.ACTIVE
    )
    session.add(op)
    session.commit()

    
    subject = create_subject(session, created_by=op.id)
    plaintext = b"CE_TEXTE_NE_DOIT_PAS_APPARAITRE_EN_CLAIR_DANS_LA_BASE"
    add_template(session, subject.pseudonym, Modality.FACE, plaintext)

    session.close()
    engine.dispose()


    with open(db_path, "rb") as f:
        db_content = f.read()


    assert plaintext not in db_content


    os.close(db_fd)
    os.remove(db_path)
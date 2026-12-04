import os
import tempfile
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.storage.models import Base, Operator, Role, OperatorStatus, Modality
from app.storage.repository import create_subject, add_template
from app.security.passwords import hash_password

def test_database_contains_no_plaintext_templates():
    # Créer une base de données temporaire sur le disque
    db_fd, db_path = tempfile.mkstemp(suffix=".db")
    engine = create_engine(f"sqlite:///{db_path}")
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(bind=engine)
    session = SessionLocal()

    # Créer un opérateur
    op = Operator(
        username="admin_plain",
        pwd_hash=hash_password("Password123!"),
        totp_secret_enc="fake",
        role=Role.ADMIN,
        status=OperatorStatus.ACTIVE
    )
    session.add(op)
    session.commit()

    # Créer un sujet et un gabarit avec un texte très reconnaissable
    subject = create_subject(session, created_by=op.id)
    plaintext = b"CE_TEXTE_NE_DOIT_PAS_APPARAITRE_EN_CLAIR_DANS_LA_BASE"
    add_template(session, subject.pseudonym, Modality.FACE, plaintext)

    session.close()
    engine.dispose()

    # Lire tout le contenu du fichier de base de données
    with open(db_path, "rb") as f:
        db_content = f.read()

    # Vérifier que le texte n'est pas présent
    assert plaintext not in db_content

    # Nettoyage
    os.close(db_fd)
    os.remove(db_path)
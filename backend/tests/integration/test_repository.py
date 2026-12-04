import pytest

from app.core.db import Base, SessionLocal, engine
from app.security.passwords import hash_password
from app.storage.models import (
    Modality,
    Operator,
    OperatorStatus,
    Role,
    SubjectStatus,
    TemplateStatus,
)
from app.storage.repository import (
    add_template,
    create_subject,
    delete_subject,
    iter_active_templates,
    revoke_subject,
)


@pytest.fixture
def db():
    Base.metadata.create_all(bind=engine)
    session = SessionLocal()
    
    # On crée un opérateur factice pour respecter la clé étrangère
    op = Operator(
        username="admin1",
        pwd_hash=hash_password("Password123!"),
        totp_secret_enc="fake",
        role=Role.ADMIN,
        status=OperatorStatus.ACTIVE
    )
    session.add(op)
    session.commit()
    
    # On yield la session ET l'id de l'opérateur
    yield session, op.id 
    
    session.close()
    Base.metadata.drop_all(bind=engine)

def test_create_subject_and_add_template(db):
    session, op_id = db
    # Création du sujet avec le bon ID
    subject = create_subject(session, created_by=op_id, label="Victime test")
    assert subject.pseudonym.startswith("P-")
    
    # Ajout d'un gabarit
    fake_template = b"Ceci est un faux embedding de 512 dimensions"
    tpl = add_template(session, subject.pseudonym, Modality.FACE, fake_template)
    
    assert tpl.version == 1
    assert tpl.status == TemplateStatus.ACTIVE

def test_versioning_and_archiving(db):
    session, op_id = db
    subject = create_subject(session, created_by=op_id)
    tpl1 = add_template(session, subject.pseudonym, Modality.FACE, b"v1")
    tpl2 = add_template(session, subject.pseudonym, Modality.FACE, b"v2")
    
    assert tpl1.version == 1
    assert tpl2.version == 2
    
    session.refresh(tpl1)
    assert tpl1.status == TemplateStatus.ARCHIVED

def test_iter_active_templates_excludes_archived(db):
    session, op_id = db
    subject = create_subject(session, created_by=op_id)
    add_template(session, subject.pseudonym, Modality.FACE, b"v1")
    add_template(session, subject.pseudonym, Modality.FACE, b"v2")
    
    active = list(iter_active_templates(session))
    assert len(active) == 1
    assert active[0][2] == b"v2"

def test_lifecycle_erase(db):
    session, op_id = db
    subject = create_subject(session, created_by=op_id, label="Secret")
    
    # On ne peut pas supprimer sans révoquer
    with pytest.raises(ValueError):
        delete_subject(session, subject.pseudonym)
        
    # On révoque
    revoke_subject(session, subject.pseudonym)
    session.refresh(subject)
    assert subject.status == SubjectStatus.REVOKED
    
    # On supprime
    delete_subject(session, subject.pseudonym)
    session.refresh(subject)
    assert subject.status == SubjectStatus.DELETED
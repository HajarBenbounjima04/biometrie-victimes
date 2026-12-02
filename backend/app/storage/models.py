import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Integer, Boolean, DateTime, ForeignKey, Text, Enum
from sqlalchemy.orm import relationship
import enum

from app.core.db import Base

def utcnow():
    return datetime.now(timezone.utc)

# --- Énumérations ---
class Role(str, enum.Enum):
    ADMIN = "ADMIN"
    ENROLLER = "ENROLLER"
    IDENTIFIER = "IDENTIFIER"
    AUDITOR = "AUDITOR"

class OperatorStatus(str, enum.Enum):
    ACTIVE = "active"
    SUSPENDED = "suspended"
    REVOKED = "revoked"

class SubjectStatus(str, enum.Enum):
    ACTIVE = "active"
    REVOKED = "revoked"
    DELETED = "deleted"

class Modality(str, enum.Enum):
    FACE = "face"
    FINGERPRINT = "fingerprint"

class TemplateStatus(str, enum.Enum):
    ACTIVE = "active"
    ARCHIVED = "archived"
    REVOKED = "revoked"
    DELETED = "deleted"

# --- Modèles ---

class Operator(Base):
    __tablename__ = "operators"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    username = Column(String, unique=True, index=True, nullable=False)
    pwd_hash = Column(String, nullable=False)
    totp_secret_enc = Column(String, nullable=False)
    totp_last_step = Column(Integer, nullable=True)
    role = Column(Enum(Role), nullable=False)
    status = Column(Enum(OperatorStatus), default=OperatorStatus.ACTIVE, nullable=False)
    pubkey = Column(Text, nullable=True) # SPKI DER base64
    failed_attempts = Column(Integer, default=0, nullable=False)
    locked_until = Column(DateTime(timezone=True), nullable=True)
    subject_pseudonym = Column(String, nullable=True) # Lien si l'opérateur est aussi une victime
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

class Subject(Base):
    __tablename__ = "subjects"

    pseudonym = Column(String, primary_key=True)
    status = Column(Enum(SubjectStatus), default=SubjectStatus.ACTIVE, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    created_by = Column(String, ForeignKey("operators.id"), nullable=False)

class IdentityMap(Base):
    __tablename__ = "identity_map"

    pseudonym = Column(String, ForeignKey("subjects.pseudonym"), primary_key=True)
    label_enc = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

class Template(Base):
    __tablename__ = "templates"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    pseudonym = Column(String, ForeignKey("subjects.pseudonym"), nullable=False, index=True)
    modality = Column(Enum(Modality), nullable=False)
    version = Column(Integer, nullable=False, default=1)
    ciphertext = Column(Text, nullable=False) # Contient nonce + ct + tag
    wrapped_dek = Column(Text, nullable=False) # DEK chiffrée par la KEK
    status = Column(Enum(TemplateStatus), default=TemplateStatus.ACTIVE, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

class Nonce(Base):
    __tablename__ = "nonces"

    value = Column(String, primary_key=True)
    operator_id = Column(String, ForeignKey("operators.id"), nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    used = Column(Boolean, default=False, nullable=False)

class RevokedToken(Base):
    __tablename__ = "revoked_tokens"

    jti = Column(String, primary_key=True)
    expires_at = Column(DateTime(timezone=True), nullable=False)

class Decision(Base):
    __tablename__ = "decisions"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    query_id = Column(String, nullable=False)
    kind = Column(String, nullable=False) # "verify" ou "identify"
    operator_id = Column(String, ForeignKey("operators.id"), nullable=False)
    candidates = Column(Text, nullable=False) # JSON
    fused_scores = Column(Text, nullable=False) # JSON
    zone = Column(String, nullable=False)
    signature = Column(Text, nullable=True)
    outcome = Column(String, nullable=True)
    validated_by = Column(String, ForeignKey("operators.id"), nullable=True)
    validated_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
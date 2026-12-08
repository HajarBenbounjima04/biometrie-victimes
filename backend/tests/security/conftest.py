import base64
import time

import pytest
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, utils

from app.core.db import Base, SessionLocal, engine
from app.security.passwords import hash_password
from app.security.sessions import create_access_token
from app.storage.models import Operator, OperatorStatus, Role


@pytest.fixture
def db():
    Base.metadata.create_all(bind=engine)
    session = SessionLocal()
    yield session
    session.close()
    Base.metadata.drop_all(bind=engine)

@pytest.fixture
def operators(db):
    """Crée un opérateur pour chaque rôle et renvoie leurs headers."""
    ops = {}
    for role in Role:
        op = Operator(
            username=f"user_{role.value}",
            pwd_hash=hash_password("Password123!"),
            totp_secret_enc="fake",
            role=role,
            status=OperatorStatus.ACTIVE
        )
        db.add(op)
        db.commit()
        token = create_access_token(op.id, op.role.value)
        ops[role.value] = {"Authorization": f"Bearer {token}"}
    return ops

@pytest.fixture
def signed_request_helper():
    """Génère une paire de clés et permet de signer un message."""
    private_key = ec.generate_private_key(ec.SECP256R1())
    pub_b64 = base64.b64encode(private_key.public_key().public_bytes(
        encoding=serialization.Encoding.DER,
        format=serialization.PublicFormat.SubjectPublicKeyInfo
    )).decode()

    def sign(method, path, nonce=None):
        if nonce is None:
            nonce = "nonce_" + str(time.time())
        timestamp = str(int(time.time()))
        message = f"{nonce}|{timestamp}|{method}|{path}"
        
        der_sig = private_key.sign(message.encode('utf-8'), ec.ECDSA(hashes.SHA256()))
        r, s = utils.decode_dss_signature(der_sig)
        p1363 = r.to_bytes(32, 'big') + s.to_bytes(32, 'big')
        sig_b64 = base64.urlsafe_b64encode(p1363).decode().rstrip("=")
        
        return {
            "X-Challenge-Nonce": nonce,
            "X-Challenge-Timestamp": timestamp,
            "X-Challenge-Signature": sig_b64
        }, pub_b64
        
    return sign

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.schemas.operators import (
    OperatorCreateRequest,
    OperatorCreateResponse,
    OperatorStatusUpdate,
    OperatorSummary,
    PubkeyUpload,
)
from app.core.audit_port import record
from app.core.db import get_session
from app.security.challenge import validate_ecdsa_pubkey
from app.security.deps import require_challenge, require_role
from app.security.passwords import hash_password
from app.security.totp import encrypt_totp_secret, generate_totp_secret, get_provisioning_uri
from app.storage.models import Operator, OperatorStatus

router = APIRouter(prefix="/operators", tags=["operators"])


@router.get("/", response_model=list[OperatorSummary])
def list_operators(
    db: Session = Depends(get_session),
    _admin: Operator = Depends(require_role("read_operators")),
):
    operators = db.query(Operator).order_by(Operator.username).all()
    return [
        OperatorSummary(
            id=operator.id,
            username=operator.username,
            role=operator.role.value,
            status=operator.status.value,
        )
        for operator in operators
    ]


@router.post("/", response_model=OperatorCreateResponse, status_code=status.HTTP_201_CREATED)
def create_operator(
    payload: OperatorCreateRequest,
    db: Session = Depends(get_session),
    current_admin: Operator = Depends(require_role("create_operator")),
    _: bool = Depends(require_challenge)
):
    existing = db.query(Operator).filter(Operator.username == payload.username).first()
    if existing:
        raise HTTPException(status_code=400, detail="Ce nom d'utilisateur est déjà pris.")

    pwd_hash = hash_password(payload.password)
    
    raw_totp_secret = generate_totp_secret()
    enc_totp_secret = encrypt_totp_secret(raw_totp_secret)
    totp_uri = get_provisioning_uri(raw_totp_secret, payload.username)

    new_op = Operator(
        username=payload.username,
        pwd_hash=pwd_hash,
        totp_secret_enc=enc_totp_secret,
        role=payload.role,
        status=OperatorStatus.ACTIVE
    )
    db.add(new_op)
    db.commit()
    db.refresh(new_op)

    return OperatorCreateResponse(
        id=new_op.id,
        username=new_op.username,
        role=new_op.role.value,
        totp_secret=raw_totp_secret,
        totp_uri=totp_uri
    )

@router.patch("/{operator_id}/status")
def update_operator_status(
    operator_id: str,
    payload: OperatorStatusUpdate,
    db: Session = Depends(get_session),
    current_admin: Operator = Depends(require_role("change_operator_status")),
    _: bool = Depends(require_challenge)
):
    operator = db.query(Operator).filter(Operator.id == operator_id).first()
    if not operator:
        raise HTTPException(status_code=404, detail="Opérateur introuvable.")

    if operator.id == current_admin.id and payload.status != OperatorStatus.ACTIVE:
        raise HTTPException(status_code=400, detail="Vous ne pouvez pas désactiver votre propre compte.")

    operator.status = payload.status
    db.commit()
    
    return {"status": "success", "new_status": operator.status.value}

@router.post("/{operator_id}/pubkey")
def register_pubkey(
    operator_id: str,
    payload: PubkeyUpload,
    db: Session = Depends(get_session),
    current_admin: Operator = Depends(require_role("register_pubkey"))
):
    operator = db.query(Operator).filter(Operator.id == operator_id).first()
    if not operator:
        raise HTTPException(status_code=404, detail="Opérateur introuvable.")

    validate_ecdsa_pubkey(payload.pubkey_spki_b64)
    
    operator.pubkey = payload.pubkey_spki_b64
    db.commit()
    
    record("PUBKEY_REGISTERED", actor=current_admin.id, target=operator_id)
    
    return {"status": "success", "message": "Clé publique enregistrée."}

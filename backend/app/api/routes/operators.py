from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.schemas.operators import (
    OperatorCreateRequest,
    OperatorCreateResponse,
    OperatorStatusUpdate,
)
from app.core.db import get_session
from app.security.deps import require_role
from app.security.passwords import hash_password
from app.security.totp import encrypt_totp_secret, generate_totp_secret, get_provisioning_uri
from app.storage.models import Operator, OperatorStatus

router = APIRouter(prefix="/operators", tags=["operators"])

@router.post("/", response_model=OperatorCreateResponse, status_code=status.HTTP_201_CREATED)
def create_operator(
    payload: OperatorCreateRequest,
    db: Session = Depends(get_session),
    current_admin: Operator = Depends(require_role("create_operator"))
):
    # Vérifier si le nom d'utilisateur existe déjà
    existing = db.query(Operator).filter(Operator.username == payload.username).first()
    if existing:
        raise HTTPException(status_code=400, detail="Ce nom d'utilisateur est déjà pris.")

    # Hachage du mot de passe
    pwd_hash = hash_password(payload.password)
    
    # Génération et chiffrement du secret TOTP
    raw_totp_secret = generate_totp_secret()
    enc_totp_secret = encrypt_totp_secret(raw_totp_secret)
    totp_uri = get_provisioning_uri(raw_totp_secret, payload.username)

    # Création de l'opérateur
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

    # On renvoie le secret en clair UNE SEULE FOIS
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
    current_admin: Operator = Depends(require_role("change_operator_status"))
):
    operator = db.query(Operator).filter(Operator.id == operator_id).first()
    if not operator:
        raise HTTPException(status_code=404, detail="Opérateur introuvable.")

    # Un admin ne peut pas se suspendre lui-même (sécurité)
    if operator.id == current_admin.id and payload.status != OperatorStatus.ACTIVE:
        raise HTTPException(status_code=400, detail="Vous ne pouvez pas désactiver votre propre compte.")

    operator.status = payload.status
    db.commit()
    
    return {"status": "success", "new_status": operator.status.value}

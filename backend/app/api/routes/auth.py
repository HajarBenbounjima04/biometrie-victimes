from datetime import datetime, timedelta, timezone

import jwt
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.api.schemas.auth import (
    ChallengeResponse,
    LoginRequest,
    RefreshRequest,
    TokenResponse,
    TotpRequest,
)
from app.core.audit_port import record
from app.core.db import get_session
from app.core.ratelimit import limiter
from app.security.challenge import issue_nonce
from app.security.deps import get_current_operator
from app.security.passwords import verify_dummy_password, verify_password
from app.security.sessions import (
    create_access_token,
    create_pre_token,
    create_refresh_token,
    decode_token,
)
from app.security.totp import verify_totp_code
from app.storage.models import Operator, OperatorStatus, RevokedToken

router = APIRouter(prefix="/auth", tags=["authentication"])

MAX_FAILED_ATTEMPTS = 5
LOCKOUT_MINUTES = 15

@router.post("/login")
@limiter.limit("10/minute")
def login(request: Request, payload: LoginRequest, db: Session = Depends(get_session)):
    operator = db.query(Operator).filter(Operator.username == payload.username).first()
    
    # Anti-énumération : si l'utilisateur n'existe pas, on vérifie un faux mot de passe
    if not operator:
        verify_dummy_password(payload.password)
        record("LOGIN_FAILURE", actor=payload.username, result="failure", details={"reason": "user_not_found"})
        raise HTTPException(status_code=401, detail="Identifiants invalides.")
        
    # Vérification du verrouillage
    if operator.locked_until and operator.locked_until.replace(tzinfo=timezone.utc) > datetime.now(timezone.utc):
        record("LOGIN_FAILURE", actor=operator.id, result="failure", details={"reason": "locked"})
        raise HTTPException(status_code=403, detail="Compte temporairement verrouillé.")

    # Vérification du mot de passe
    if not verify_password(payload.password, operator.pwd_hash):
        operator.failed_attempts += 1
        if operator.failed_attempts >= MAX_FAILED_ATTEMPTS:
            operator.locked_until = datetime.now(timezone.utc) + timedelta(minutes=LOCKOUT_MINUTES)
            record("ACCOUNT_LOCKED", actor=operator.id, result="failure")
        db.commit()
        record("LOGIN_FAILURE", actor=operator.id, result="failure", details={"reason": "wrong_password"})
        raise HTTPException(status_code=401, detail="Identifiants invalides.")
        
    # Succès : on remet le compteur à zéro
    operator.failed_attempts = 0
    operator.locked_until = None
    db.commit()
    
    pre_token = create_pre_token(operator.id)
    return {"status": "totp_required", "pre_token": pre_token}

@router.post("/totp", response_model=TokenResponse)
@limiter.limit("10/minute")
def verify_totp(request: Request, payload: TotpRequest, db: Session = Depends(get_session)):
    try:
        decoded = decode_token(payload.pre_token, expected_type="pre")
        operator_id = decoded["sub"]
    except jwt.InvalidTokenError:
        record("TOTP_FAILURE", result="failure", details={"reason": "invalid_pre_token"})
        raise HTTPException(status_code=401, detail="Jeton temporaire invalide ou expiré.")
        
    operator = db.query(Operator).filter(Operator.id == operator_id).first()
    if not operator or operator.status != OperatorStatus.ACTIVE:
        record("TOTP_FAILURE", actor=operator_id, result="failure", details={"reason": "operator_inactive"})
        raise HTTPException(status_code=401, detail="Opérateur invalide.")
        
    is_valid, new_step = verify_totp_code(
        operator.totp_secret_enc, 
        payload.code, 
        operator.totp_last_step
    )
    
    if not is_valid:
        record("TOTP_FAILURE", actor=operator.id, result="failure", details={"reason": "invalid_code"})
        raise HTTPException(status_code=401, detail="Code TOTP invalide ou déjà utilisé.")
        
    operator.totp_last_step = new_step
    db.commit()
    
    access_token = create_access_token(operator.id, operator.role.value)
    refresh_token = create_refresh_token(operator.id)
    
    record("LOGIN_SUCCESS", actor=operator.id, details={"method": "totp"})
    
    return TokenResponse(access_token=access_token, refresh_token=refresh_token)

@router.post("/refresh", response_model=TokenResponse)
def refresh(payload: RefreshRequest, db: Session = Depends(get_session)):
    try:
        decoded = decode_token(payload.refresh_token, expected_type="refresh")
    except jwt.InvalidTokenError:
        record("TOKEN_REFRESH_FAILURE", result="failure", details={"reason": "invalid_token"})
        raise HTTPException(status_code=401, detail="Jeton de rafraîchissement invalide.")
        
    jti = decoded["jti"]
    operator_id = decoded["sub"]
    
    revoked = db.query(RevokedToken).filter(RevokedToken.jti == jti).first()
    if revoked:
        record("REPLAY_REJECTED", actor=operator_id, result="failure", details={"jti": jti})
        raise HTTPException(status_code=401, detail="Jeton déjà utilisé.")
        
    operator = db.query(Operator).filter(Operator.id == operator_id).first()
    if not operator or operator.status != OperatorStatus.ACTIVE:
        record("TOKEN_REFRESH_FAILURE", actor=operator_id, result="failure", details={"reason": "operator_inactive"})
        raise HTTPException(status_code=401, detail="Opérateur inactif.")
        
    new_revoked = RevokedToken(jti=jti, expires_at=datetime.fromtimestamp(decoded["exp"], tz=timezone.utc))
    db.add(new_revoked)
    db.commit()
    
    new_access = create_access_token(operator.id, operator.role.value)
    new_refresh = create_refresh_token(operator.id)
    
    record("TOKEN_REFRESH", actor=operator.id)
    
    return TokenResponse(access_token=new_access, refresh_token=new_refresh)

@router.post("/logout")
def logout(payload: RefreshRequest, db: Session = Depends(get_session)):
    try:
        decoded = decode_token(payload.refresh_token, expected_type="refresh")
        jti = decoded["jti"]
        operator_id = decoded["sub"]
        
        new_revoked = RevokedToken(jti=jti, expires_at=datetime.fromtimestamp(decoded["exp"], tz=timezone.utc))
        db.add(new_revoked)
        db.commit()
        
        record("LOGOUT", actor=operator_id)
        
    except jwt.InvalidTokenError:
        pass
        
    return {"status": "logged_out"}

@router.get("/challenge", response_model=ChallengeResponse)
def get_challenge(
    db: Session = Depends(get_session),
    current_operator: Operator = Depends(get_current_operator)
):
    nonce = issue_nonce(db, current_operator.id)
    return ChallengeResponse(nonce=nonce)


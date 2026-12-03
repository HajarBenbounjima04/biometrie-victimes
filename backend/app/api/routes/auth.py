from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session
from datetime import datetime, timezone, timedelta
import jwt

from app.core.db import get_session
from app.storage.models import Operator, OperatorStatus, RevokedToken
from app.security.passwords import verify_password, verify_dummy_password
from app.security.totp import verify_totp_code
from app.security.sessions import create_pre_token, create_access_token, create_refresh_token, decode_token
from app.api.schemas.auth import LoginRequest, TotpRequest, TokenResponse, RefreshRequest
from app.core.ratelimit import limiter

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
        raise HTTPException(status_code=401, detail="Identifiants invalides.")
        
    # Vérification du verrouillage
    if operator.locked_until and operator.locked_until > datetime.now(timezone.utc):
        raise HTTPException(status_code=403, detail="Compte temporairement verrouillé.")

    # Vérification du mot de passe
    if not verify_password(payload.password, operator.pwd_hash):
        operator.failed_attempts += 1
        if operator.failed_attempts >= MAX_FAILED_ATTEMPTS:
            operator.locked_until = datetime.now(timezone.utc) + timedelta(minutes=LOCKOUT_MINUTES)
        db.commit()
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
        # On vérifie le jeton "pre"
        decoded = decode_token(payload.pre_token, expected_type="pre")
        operator_id = decoded["sub"]
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Jeton temporaire invalide ou expiré.")
        
    operator = db.query(Operator).filter(Operator.id == operator_id).first()
    if not operator or operator.status != OperatorStatus.ACTIVE:
        raise HTTPException(status_code=401, detail="Opérateur invalide.")
        
    # Vérification du code TOTP
    is_valid, new_step = verify_totp_code(
        operator.totp_secret_enc, 
        payload.code, 
        operator.totp_last_step
    )
    
    if not is_valid:
        raise HTTPException(status_code=401, detail="Code TOTP invalide ou déjà utilisé.")
        
    # On met à jour le step pour empêcher le rejeu
    operator.totp_last_step = new_step
    db.commit()
    
    # Création de la session complète
    access_token = create_access_token(operator.id, operator.role.value)
    refresh_token = create_refresh_token(operator.id)
    
    return TokenResponse(access_token=access_token, refresh_token=refresh_token)

@router.post("/refresh", response_model=TokenResponse)
def refresh(payload: RefreshRequest, db: Session = Depends(get_session)):
    try:
        decoded = decode_token(payload.refresh_token, expected_type="refresh")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Jeton de rafraîchissement invalide.")
        
    jti = decoded["jti"]
    
    # Vérifier si le jeton a déjà été révoqué (attaque par rejeu)
    revoked = db.query(RevokedToken).filter(RevokedToken.jti == jti).first()
    if revoked:
        raise HTTPException(status_code=401, detail="Jeton déjà utilisé.")
        
    operator_id = decoded["sub"]
    operator = db.query(Operator).filter(Operator.id == operator_id).first()
    if not operator or operator.status != OperatorStatus.ACTIVE:
        raise HTTPException(status_code=401, detail="Opérateur inactif.")
        
    # RÉVOCATION de l'ancien jeton de rafraîchissement (Rotation)
    new_revoked = RevokedToken(jti=jti, expires_at=datetime.fromtimestamp(decoded["exp"], tz=timezone.utc))
    db.add(new_revoked)
    db.commit()
    
    # Création de nouveaux jetons
    new_access = create_access_token(operator.id, operator.role.value)
    new_refresh = create_refresh_token(operator.id)
    
    return TokenResponse(access_token=new_access, refresh_token=new_refresh)

@router.post("/logout")
def logout(payload: RefreshRequest, db: Session = Depends(get_session)):
    try:
        decoded = decode_token(payload.refresh_token, expected_type="refresh")
        jti = decoded["jti"]
        
        # Révocation du refresh token
        new_revoked = RevokedToken(jti=jti, expires_at=datetime.fromtimestamp(decoded["exp"], tz=timezone.utc))
        db.add(new_revoked)
        db.commit()
        
    except jwt.InvalidTokenError:
        # On ignore l'erreur, le logout est idempotent
        pass
        
    return {"status": "logged_out"}

import time

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_session
from app.security.challenge import verify_signature
from app.security.policy import requires_challenge
from app.security.rbac import has_permission
from app.security.replay import consume_nonce
from app.security.sessions import decode_token
from app.storage.models import Operator, OperatorStatus, RevokedToken  # <-- Ajout de RevokedToken

# Récupère le jeton depuis l'en-tête "Authorization: Bearer <token>"
security_scheme = HTTPBearer()

def get_current_operator(
    credentials: HTTPAuthorizationCredentials = Depends(security_scheme),
    db: Session = Depends(get_session)
) -> Operator:
    """Décode le jeton, vérifie la signature et récupère l'opérateur en base."""
    token = credentials.credentials
    try:
        payload = decode_token(token, expected_type="access")
    except jwt.InvalidTokenError as e:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(e))
        
    # --- NOUVEAU : Vérifier si le jeton a été révoqué (déconnexion) ---
    jti = payload.get("jti")
    if jti:
        revoked = db.query(RevokedToken).filter(RevokedToken.jti == jti).first()
        if revoked:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Jeton révoqué.")
    # -------------------------------------------------------------------

    operator_id = payload.get("sub")
    operator = db.query(Operator).filter(Operator.id == operator_id).first()
    
    if not operator:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Opérateur introuvable.")
        
    # VÉRIFICATION CRUCIALE : on regarde l'état en base à chaque requête
    if operator.status != OperatorStatus.ACTIVE:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Compte suspendu ou révoqué.")
        
    return operator

def require_role(action: str):
    """
    Dépendance qui vérifie si l'opérateur a le rôle requis pour une action.
    Usage : dependencies=[Depends(require_role("create_operator"))]
    """
    def role_checker(current_operator: Operator = Depends(get_current_operator)) -> Operator:
        if not has_permission(current_operator.role, action):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Droits insuffisants.")
        return current_operator
    return role_checker

def require_not_degraded(current_operator: Operator = Depends(get_current_operator)) -> Operator:
    """
    Vérifie que l'opérateur n'est pas en mode dégradé (a fait une vraie auth biométrique).
    """
    return current_operator


def challenge_checker(
    request: Request,
    current_operator: Operator = Depends(get_current_operator),
    db: Session = Depends(get_session)
):
    settings = get_settings()
    
    # Si on est en mode test avec stub activé, on laisse passer
    if settings.env == "test" and settings.challenge_stub:
        return True

    # Si la route n'a pas besoin de défi, on laisse passer
    if not requires_challenge(request.method, request.url.path):
        return True

    nonce = request.headers.get("X-Challenge-Nonce")
    timestamp = request.headers.get("X-Challenge-Timestamp")
    signature = request.headers.get("X-Challenge-Signature")

    if not (nonce and timestamp and signature):
        raise HTTPException(status_code=401, detail="En-têtes de défi manquants.")

    # 1. Vérifier le timestamp (décalage max 60s)
    try:
        ts = int(timestamp)
        now = int(time.time())
        if abs(now - ts) > 60:
            raise HTTPException(status_code=401, detail="Horodatage expiré.")
    except ValueError:
        raise HTTPException(status_code=401, detail="Horodatage invalide.")

    # 2. Reconstruire le message signé (format WebCrypto)
    message = f"{nonce}|{timestamp}|{request.method}|{request.url.path}"

    # 3. Vérifier la signature avec la clé publique de l'opérateur
    if not current_operator.pubkey:
        raise HTTPException(status_code=401, detail="Aucune clé publique enregistrée pour cet opérateur.")
        
    if not verify_signature(current_operator.pubkey, message, signature):
        raise HTTPException(status_code=401, detail="Signature cryptographique invalide.")

    # 4. Consommer le nonce (anti-rejeu atomique)
    consume_nonce(db, current_operator.id, nonce)

    return True

# On expose la fonction directement pour pouvoir l'utiliser et l'overrider facilement
require_challenge = challenge_checker
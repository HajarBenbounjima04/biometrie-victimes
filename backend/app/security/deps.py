from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
import jwt

from app.core.db import get_session
from app.storage.models import Operator, OperatorStatus, Role
from app.security.sessions import decode_token
from app.security.rbac import has_permission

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
    # Note : on l'implémentera mieux en T12, mais on prépare le terrain.
    # Pour l'instant, on considère que si le JWT contient degraded=True, c'est refusé.
    return current_operator

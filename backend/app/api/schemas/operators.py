from pydantic import BaseModel
from app.storage.models import Role, OperatorStatus

class OperatorCreateRequest(BaseModel):
    username: str
    password: str
    role: Role

class OperatorCreateResponse(BaseModel):
    id: str
    username: str
    role: str
    totp_secret: str # Renvoyé UNE SEULE FOIS pour configurer l'application d'authentification
    totp_uri: str

class OperatorStatusUpdate(BaseModel):
    status: OperatorStatus

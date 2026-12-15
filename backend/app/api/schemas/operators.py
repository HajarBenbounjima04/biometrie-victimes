from pydantic import BaseModel

from app.storage.models import OperatorStatus, Role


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


class OperatorSummary(BaseModel):
    id: str
    username: str
    role: str
    status: str


class PubkeyUpload(BaseModel):
    pubkey_spki_b64: str
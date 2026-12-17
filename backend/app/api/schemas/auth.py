from pydantic import BaseModel


class LoginRequest(BaseModel):
    username: str
    password: str

class TotpRequest(BaseModel):
    pre_token: str
    code: str

class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"

class RefreshRequest(BaseModel):
    refresh_token: str

class ChallengeResponse(BaseModel):
    nonce: str


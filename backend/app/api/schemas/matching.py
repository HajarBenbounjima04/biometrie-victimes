from typing import Literal

from pydantic import AliasChoices, BaseModel, Field


class VerifyResponse(BaseModel):
    decision_id: str
    pseudonym: str
    zone: str
    fused_score: float
    mode: str
    thresholds_version: str
    face_score: float | None = None
    finger_score: float | None = None


class CandidateOut(BaseModel):
    decision_id: str  # une décision par candidat : l'humain valide candidat par candidat
    pseudonym: str
    fused_score: float
    zone: str
    rank: int
    ambiguous: bool
    face_score: float | None = None
    finger_score: float | None = None


class IdentifyResponse(BaseModel):
    query_id: str
    zone: str
    candidates: list[CandidateOut]


class ValidateRequest(BaseModel):
    decision: Literal["CONFIRMED", "REJECTED"] = Field(
        validation_alias=AliasChoices("decision", "outcome"),
        description="Décision de l'opérateur humain",
    )
    comment: str | None = Field(default=None, max_length=500)


class ValidateResponse(BaseModel):
    decision_id: str
    outcome: str
    status: str = "validated"

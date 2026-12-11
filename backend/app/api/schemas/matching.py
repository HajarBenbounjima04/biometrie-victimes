from typing import Literal

from pydantic import BaseModel, Field


class ModalityScores(BaseModel):
    face: float | None = None
    fingerprint: float | None = None


class VerifyResponse(BaseModel):
    decision_id: str
    pseudonym: str
    zone: str
    fused_score: float
    mode: str
    thresholds_version: str
    scores: ModalityScores


class CandidateOut(BaseModel):
    pseudonym: str
    fused_score: float
    zone: str
    rank: int
    ambiguous: bool


class IdentifyResponse(BaseModel):
    decision_id: str
    zone: str
    candidates: list[CandidateOut]


class ValidateRequest(BaseModel):
    outcome: Literal["CONFIRMED", "REJECTED"] = Field(description="Décision de l'opérateur humain")


class ValidateResponse(BaseModel):
    decision_id: str
    outcome: str

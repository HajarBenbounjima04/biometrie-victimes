from enum import Enum

from pydantic import BaseModel, ConfigDict


class Zone(str, Enum):
    ACCEPT = "ACCEPT"
    REVIEW = "REVIEW"
    REJECT = "REJECT"


class DecisionResult(BaseModel):
    model_config = ConfigDict(frozen=True)

    zone: Zone
    fused_score: float
    mode: str
    thresholds_version: str


class CandidateScores(BaseModel):
    model_config = ConfigDict(frozen=True)

    pseudonym: str
    face: float | None = None
    fingerprint: float | None = None


class RankedCandidate(BaseModel):
    model_config = ConfigDict(frozen=True)

    pseudonym: str
    fused_score: float
    zone: Zone
    rank: int
    ambiguous: bool

from enum import Enum

from pydantic import BaseModel, ConfigDict


class FusionMode(str, Enum):
    BOTH = "BOTH"
    FACE_ONLY = "FACE_ONLY"
    FINGERPRINT_ONLY = "FINGERPRINT_ONLY"


class FusionResult(BaseModel):
    model_config = ConfigDict(frozen=True)

    score: float
    mode: FusionMode
    face_norm: float | None = None
    fp_norm: float | None = None

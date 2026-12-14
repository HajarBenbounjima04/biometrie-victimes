from datetime import datetime

from pydantic import BaseModel


class FaceQuality(BaseModel):
    face_px: int
    sharpness: float
    det_score: float


class EnrolledTemplate(BaseModel):
    modality: str
    version: int
    quality: FaceQuality | None = None  # score qualité renvoyé à l'opérateur (jamais le gabarit)


class EnrollResponse(BaseModel):
    pseudonym: str
    modality: str  # "face", "fingerprint" ou "multimodal"
    version: int  # version la plus élevée parmi les gabarits créés
    quality: dict | None = None  # ex. {"face": {...}, "fingerprint": "ok"}
    templates: list[EnrolledTemplate]


class TemplateMeta(BaseModel):
    modality: str
    version: int
    status: str


class SubjectMeta(BaseModel):
    pseudonym: str
    status: str
    created_at: datetime
    templates: list[TemplateMeta]


class SubjectListItem(BaseModel):
    pseudonym: str
    status: str


class SubjectListResponse(BaseModel):
    created_at: datetime


class SubjectList(BaseModel):
    items: list[SubjectListItem]
    total: int
    limit: int
    offset: int

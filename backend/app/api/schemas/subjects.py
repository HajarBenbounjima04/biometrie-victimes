from datetime import datetime

from pydantic import BaseModel


class EnrollResponse(BaseModel):
    pseudonym: str
    modality: str
    version: int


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
    items: list[SubjectListItem]
    total: int
    limit: int
    offset: int

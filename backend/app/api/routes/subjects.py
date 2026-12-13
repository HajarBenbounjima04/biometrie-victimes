"""Cycle de vie d'un sujet : enrôlement visage, ré-enrôlement, consultation, révocation, effacement."""

from typing import Annotated

from app.api.schemas.subjects import (
    EnrollResponse,
    SubjectListItem,
    SubjectListResponse,
    SubjectMeta,
    TemplateMeta,
)
from app.api.validation import read_upload
from app.biometrics.errors import AcquisitionError
from app.biometrics.face import extract_template, serialize_template
from app.core.audit_port import record
from app.core.db import get_session
from app.security.deps import require_challenge, require_role
from app.storage import repository
from app.storage.models import Modality, Operator, Subject, Template
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.orm import Session

router = APIRouter(prefix="/subjects", tags=["subjects"])

MAX_LABEL_LENGTH = 200
NOT_FOUND = "Sujet introuvable."


def _face_bytes(image_bytes: bytes) -> bytes:
    """Image -> gabarit sérialisé (CPU : exécuté hors de la boucle asynchrone)."""
    return serialize_template(extract_template(image_bytes))


async def _extract_or_audit(file: UploadFile, operator: Operator, event: str, target=None) -> bytes:
    try:
        image_bytes = await read_upload(file)
        return await run_in_threadpool(_face_bytes, image_bytes)
    except AcquisitionError as exc:
        # Le détail technique va au journal, jamais au client.
        record(event, actor=operator.id, target=target, result="failure",
               details={"code": exc.code, "detail": exc.message})
        raise


def _get_subject_or_404(db: Session, pseudonym: str) -> Subject:
    subject = db.query(Subject).filter(Subject.pseudonym == pseudonym).first()
    if subject is None:
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    return subject


@router.get("", response_model=SubjectListResponse)
def list_subjects(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_session),
    _operator: Operator = Depends(require_role("read_subject_meta")),
):
    query = db.query(Subject)
    total = query.count()
    subjects = (
        query.order_by(Subject.created_at.desc(), Subject.pseudonym)
        .offset(offset)
        .limit(limit)
        .all()
    )
    return SubjectListResponse(
        items=[
            SubjectListItem(pseudonym=subject.pseudonym, status=subject.status.value)
            for subject in subjects
        ],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.post("/", response_model=EnrollResponse, status_code=status.HTTP_201_CREATED)
async def enroll_subject(
    image: Annotated[UploadFile, File(description="Photo JPEG/PNG du visage")],
    label: Annotated[str | None, Form(max_length=MAX_LABEL_LENGTH)] = None,
    db: Session = Depends(get_session),
    operator: Operator = Depends(require_role("enroll_subject")),
    _challenge: bool = Depends(require_challenge),
):
    # On extrait AVANT de créer le sujet : une image refusée ne laisse aucun sujet orphelin.
    data = await _extract_or_audit(image, operator, "ENROLL_FAILED")
    label = (label or "").strip() or None
    subject = repository.create_subject(db, created_by=operator.id, label=label)
    template = repository.add_template(db, subject.pseudonym, Modality.FACE, data)
    record("ENROLL_SUBJECT", actor=operator.id, target=subject.pseudonym)
    return EnrollResponse(pseudonym=subject.pseudonym, modality="face", version=template.version)


@router.post("/{pseudonym}/face", response_model=EnrollResponse, status_code=status.HTTP_201_CREATED)
async def reenroll_face(
    pseudonym: str,
    image: Annotated[UploadFile, File(description="Nouvelle photo JPEG/PNG du visage")],
    db: Session = Depends(get_session),
    operator: Operator = Depends(require_role("enroll_subject")),
    _challenge: bool = Depends(require_challenge),
):
    _get_subject_or_404(db, pseudonym)
    data = await _extract_or_audit(image, operator, "REENROLL_FAILED", target=pseudonym)
    try:
        template = repository.add_template(db, pseudonym, Modality.FACE, data)
    except ValueError:  # sujet révoqué ou supprimé
        raise HTTPException(status_code=409, detail="Sujet inactif.") from None
    record("REENROLL_FACE", actor=operator.id, target=pseudonym, details={"version": template.version})
    return EnrollResponse(pseudonym=pseudonym, modality="face", version=template.version)


@router.get("/{pseudonym}", response_model=SubjectMeta)
def get_subject(
    pseudonym: str,
    db: Session = Depends(get_session),
    operator: Operator = Depends(require_role("read_subject_meta")),
):
    """Métadonnées seulement : ni libellé d'identité, ni gabarit."""
    subject = _get_subject_or_404(db, pseudonym)
    templates = (
        db.query(Template)
        .filter(Template.pseudonym == pseudonym)
        .order_by(Template.modality, Template.version)
        .all()
    )
    return SubjectMeta(
        pseudonym=subject.pseudonym,
        status=subject.status.value,
        created_at=subject.created_at,
        templates=[
            TemplateMeta(modality=t.modality.value, version=t.version, status=t.status.value)
            for t in templates
        ],
    )


@router.post("/{pseudonym}/revoke")
def revoke_subject(
    pseudonym: str,
    db: Session = Depends(get_session),
    operator: Operator = Depends(require_role("revoke_subject")),
    _challenge: bool = Depends(require_challenge),
):
    _get_subject_or_404(db, pseudonym)
    repository.revoke_subject(db, pseudonym)
    record("REVOKE_SUBJECT", actor=operator.id, target=pseudonym)
    return {"status": "revoked"}


@router.delete("/{pseudonym}")
def delete_subject(
    pseudonym: str,
    db: Session = Depends(get_session),
    operator: Operator = Depends(require_role("delete_subject")),
    _challenge: bool = Depends(require_challenge),
):
    _get_subject_or_404(db, pseudonym)
    try:
        repository.delete_subject(db, pseudonym)
    except ValueError:
        raise HTTPException(status_code=409, detail="Le sujet doit être révoqué avant suppression.") from None
    record("DELETE_SUBJECT", actor=operator.id, target=pseudonym)
    return {"status": "deleted"}

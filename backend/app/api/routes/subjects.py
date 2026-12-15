"""Cycle de vie d'un sujet : enrôlement (visage et/ou empreinte), mise à jour, consultation, révocation, effacement."""

from typing import Annotated

from fastapi import APIRouter, Depends, Form, HTTPException, Query, UploadFile, status
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.orm import Session

from app.api.schemas.subjects import (
    EnrolledTemplate,
    EnrollResponse,
    FaceQuality,
    SubjectList,
    SubjectListItem,
    SubjectMeta,
    TemplateMeta,
)
from app.api.validation import ProbeFiles, probe_files, read_upload
from app.biometrics import face, fingerprint
from app.biometrics.errors import PROBE_MISSING, AcquisitionError
from app.core.audit_port import record
from app.core.db import get_session
from app.security.deps import require_challenge, require_role
from app.storage import repository
from app.storage.models import Modality, Operator, Subject, SubjectStatus, Template

router = APIRouter(prefix="/subjects", tags=["subjects"])

MAX_LABEL_LENGTH = 200
MAX_LIST_LIMIT = 100
NOT_FOUND = "Sujet introuvable."


def _extract_templates(face_bytes: bytes | None, fp_bytes: bytes | None):
    """Images -> gabarits sérialisés (CPU : exécuté hors de la boucle asynchrone)."""
    items = []
    if face_bytes is not None:
        template, quality = face.extract_template_with_quality(face_bytes)
        items.append(
            (
                Modality.FACE,
                face.serialize_template(template),
                FaceQuality(
                    face_px=quality.face_px,
                    sharpness=round(quality.sharpness, 1),
                    det_score=round(quality.det_score, 3),
                ),
            )
        )
    if fp_bytes is not None:
        items.append(
            (Modality.FINGERPRINT, fingerprint.serialize_template(fingerprint.extract_template(fp_bytes)), None)
        )
    return items


async def _prepare(
    face_file: UploadFile | None,
    fp_file: UploadFile | None,
    operator: Operator,
    event: str,
    target: str | None = None,
):
    """Valide et extrait toutes les images AVANT d'écrire quoi que ce soit en base."""
    try:
        if face_file is None and fp_file is None:
            raise AcquisitionError(PROBE_MISSING, "no image provided")
        face_bytes = await read_upload(face_file) if face_file is not None else None
        fp_bytes = (
            await read_upload(fp_file, too_large_code="FP_TOO_LARGE", empty_code="FP_DECODE_ERROR")
            if fp_file is not None
            else None
        )
        return await run_in_threadpool(_extract_templates, face_bytes, fp_bytes)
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


@router.get("", response_model=SubjectList)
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
    return SubjectList(
        items=[
            SubjectListItem(pseudonym=subject.pseudonym, status=subject.status.value)
            for subject in subjects
        ],
        total=total,
        limit=limit,
        offset=offset,
    )

def _store(db: Session, pseudonym: str, items) -> list[EnrolledTemplate]:
    stored = []
    for modality, data, quality in items:
        template = repository.add_template(db, pseudonym, modality, data)
        stored.append(
            EnrolledTemplate(modality=modality.value, version=template.version, quality=quality)
        )
    return stored


def _enroll_response(pseudonym: str, stored: list[EnrolledTemplate]) -> EnrollResponse:
    modalities = {t.modality for t in stored}
    quality: dict = {}
    for t in stored:
        quality[t.modality] = t.quality.model_dump() if t.quality else "ok"
    return EnrollResponse(
        pseudonym=pseudonym,
        modality="multimodal" if len(modalities) > 1 else next(iter(modalities)),
        version=max(t.version for t in stored),
        quality=quality,
        templates=stored,
    )


@router.post("/", response_model=EnrollResponse, status_code=status.HTTP_201_CREATED)
async def enroll_subject(
    files: ProbeFiles = Depends(probe_files),
    label: Annotated[str | None, Form(max_length=MAX_LABEL_LENGTH)] = None,
    db: Session = Depends(get_session),
    operator: Operator = Depends(require_role("enroll_subject")),
    _challenge: bool = Depends(require_challenge),
):
    # On extrait AVANT de créer le sujet : une image refusée ne laisse aucun sujet orphelin.
    items = await _prepare(files.face, files.fingerprint, operator, "ENROLL_FAILED")
    label = (label or "").strip() or None
    subject = repository.create_subject(db, created_by=operator.id, label=label)
    stored = _store(db, subject.pseudonym, items)
    record("ENROLL_SUBJECT", actor=operator.id, target=subject.pseudonym,
           details={"count": len(stored), "version": max(t.version for t in stored)})
    return _enroll_response(subject.pseudonym, stored)


@router.put("/{pseudonym}", response_model=EnrollResponse)
async def update_subject(
    pseudonym: str,
    files: ProbeFiles = Depends(probe_files),
    db: Session = Depends(get_session),
    operator: Operator = Depends(require_role("enroll_subject")),
    _challenge: bool = Depends(require_challenge),
):
    """Mise à jour : une nouvelle version par modalité fournie (l'ancienne est archivée)."""
    _get_subject_or_404(db, pseudonym)
    items = await _prepare(files.face, files.fingerprint, operator, "REENROLL_FAILED", target=pseudonym)
    try:
        stored = _store(db, pseudonym, items)
    except ValueError:  # sujet révoqué ou supprimé
        raise HTTPException(status_code=409, detail="Sujet inactif.") from None
    record("TEMPLATE_UPDATED", actor=operator.id, target=pseudonym,
           details={"count": len(stored), "version": max(t.version for t in stored)})
    return _enroll_response(pseudonym, stored)


@router.get("", response_model=SubjectList)
def list_subjects(
    limit: Annotated[int, Query(ge=1, le=MAX_LIST_LIMIT)] = 10,
    offset: Annotated[int, Query(ge=0)] = 0,
    db: Session = Depends(get_session),
    operator: Operator = Depends(require_role("read_subject_meta")),
):
    """Liste paginée (pseudonyme, statut, date) : jamais de libellé d'identité ni de gabarit.

    Les sujets effacés n'apparaissent pas. Tri : plus récents d'abord.
    """
    query = db.query(Subject).filter(Subject.status != SubjectStatus.DELETED)
    total = query.count()
    rows = (
        query.order_by(Subject.created_at.desc(), Subject.pseudonym)
        .offset(offset)
        .limit(limit)
        .all()
    )
    return SubjectList(
        items=[
            SubjectListItem(pseudonym=r.pseudonym, status=r.status.value, created_at=r.created_at)
            for r in rows
        ],
        total=total,
        limit=limit,
        offset=offset,
    )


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

"""Vérification 1:1 (/verify) et identification 1:N expérimentale (/identify).

L'API ne fait qu'orchestrer : extraction (biometrics) -> scores (services.matching) ->
décision (decision) -> décision signée en base + journal. Un humain valide toujours ensuite
(``POST /decisions/{id}/validate``).
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Form, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.orm import Session

from app.api.schemas.matching import CandidateOut, IdentifyResponse, VerifyResponse
from app.api.validation import ProbeFiles, probe_files, read_upload
from app.biometrics.errors import NO_COMPARABLE_TEMPLATE, AcquisitionError
from app.core.audit_port import record
from app.core.db import get_session
from app.decision import CandidateScores, decide_identification, decide_verification
from app.security.deps import require_challenge, require_role
from app.services import decisions as decision_store
from app.services import matching
from app.storage.models import Operator, Subject, SubjectStatus

router = APIRouter(tags=["matching"])

MAX_TOP_K = 20


async def _read_probe(
    face: UploadFile | None, fingerprint: UploadFile | None, operator: Operator, event: str
) -> matching.Probe:
    try:
        face_bytes = await read_upload(face) if face is not None else None
        fp_bytes = (
            await read_upload(
                fingerprint, too_large_code="FP_TOO_LARGE", empty_code="FP_DECODE_ERROR"
            )
            if fingerprint is not None
            else None
        )
        return await run_in_threadpool(matching.extract_probe, face_bytes, fp_bytes)
    except AcquisitionError as exc:
        # Le détail technique va au journal, jamais au client.
        record(event, actor=operator.id, result="failure",
               details={"code": exc.code, "detail": exc.message})
        raise


@router.post("/verify", response_model=VerifyResponse)
async def verify(
    pseudonym: Annotated[str, Form(min_length=1, max_length=64)],
    files: ProbeFiles = Depends(probe_files),
    db: Session = Depends(get_session),
    operator: Operator = Depends(require_role("verify_1to1")),
    _challenge: bool = Depends(require_challenge),
):
    subject = (
        db.query(Subject)
        .filter(Subject.pseudonym == pseudonym, Subject.status == SubjectStatus.ACTIVE)
        .first()
    )
    if subject is None:
        raise HTTPException(status_code=404, detail="Sujet introuvable.")

    probe = await _read_probe(files.face, files.fingerprint, operator, "VERIFY_FAILED")
    scores = (await run_in_threadpool(matching.score_probe, db, probe, pseudonym)).get(pseudonym)
    if not scores:
        record("VERIFY_FAILED", actor=operator.id, target=pseudonym, result="failure",
               details={"code": NO_COMPARABLE_TEMPLATE})
        raise AcquisitionError(NO_COMPARABLE_TEMPLATE, "subject has no template for the probe modalities")

    result = decide_verification(face=scores.get("face"), fingerprint=scores.get("fingerprint"))
    row = decision_store.save_decision(
        db, kind="verify", operator_id=operator.id,
        candidates=[{"pseudonym": pseudonym}], fused_scores=[result.fused_score],
        zone=result.zone.value,
    )
    record("VERIFY", actor=operator.id, target=pseudonym,
           details={"decision_id": row.id, "zone": result.zone.value, "mode": result.mode})
    return VerifyResponse(
        decision_id=row.id, pseudonym=pseudonym, zone=result.zone.value,
        fused_score=result.fused_score, mode=result.mode,
        thresholds_version=result.thresholds_version,
        face_score=scores.get("face"), finger_score=scores.get("fingerprint"),
    )


@router.post("/identify", response_model=IdentifyResponse)
async def identify(
    files: ProbeFiles = Depends(probe_files),
    top_k: Annotated[int, Form(ge=1, le=MAX_TOP_K)] = 5,
    db: Session = Depends(get_session),
    operator: Operator = Depends(require_role("identify_1toN")),
    _challenge: bool = Depends(require_challenge),
):
    probe = await _read_probe(files.face, files.fingerprint, operator, "IDENTIFY_FAILED")
    all_scores = await run_in_threadpool(matching.score_probe, db, probe, None)

    candidates = [
        CandidateScores(pseudonym=p, face=s.get("face"), fingerprint=s.get("fingerprint"))
        for p, s in all_scores.items()
        if s
    ]
    ranked = decide_identification(candidates, top_k=top_k) if candidates else []
    # Zone globale = celle du meilleur candidat ; un résultat ambigu est toujours à revoir.
    zone = ("REVIEW" if ranked[0].ambiguous else ranked[0].zone.value) if ranked else "REJECT"

    # Une décision signée par candidat (même query_id) : l'humain valide candidat par candidat.
    query_id = str(uuid.uuid4())
    out = []
    for cand in ranked:
        row = decision_store.save_decision(
            db, kind="identify", operator_id=operator.id, query_id=query_id,
            candidates=[cand.model_dump(mode="json")], fused_scores=[cand.fused_score],
            zone=cand.zone.value,
        )
        scores = all_scores[cand.pseudonym]
        out.append(CandidateOut(
            decision_id=row.id, **cand.model_dump(mode="json"),
            face_score=scores.get("face"), finger_score=scores.get("fingerprint"),
        ))
    record("IDENTIFY", actor=operator.id,
           details={"query_id": query_id, "zone": zone, "returned": len(ranked)})
    return IdentifyResponse(query_id=query_id, zone=zone, candidates=out)

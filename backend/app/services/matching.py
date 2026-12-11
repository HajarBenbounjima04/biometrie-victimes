"""Comparaison d'une acquisition (sonde) avec les gabarits stockés : scores par modalité.

Ce module ne décide rien (c'est le rôle de ``app.decision``) et ne renvoie que des scores
et des pseudonymes. Les gabarits déchiffrés ne vivent qu'en mémoire, le temps de la comparaison.
"""

import logging
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.biometrics import face, fingerprint
from app.biometrics.errors import PROBE_MISSING, AcquisitionError, TemplateError
from app.storage import repository
from app.storage.models import Modality

logger = logging.getLogger(__name__)

Scores = dict[str, dict[str, float]]  # pseudonyme -> {"face": s, "fingerprint": s}


@dataclass(frozen=True)
class Probe:
    face_template: face.FaceTemplate | None = None
    fingerprint_template: fingerprint.FingerprintTemplate | None = None


def extract_probe(face_bytes: bytes | None, fingerprint_bytes: bytes | None) -> Probe:
    """Images -> gabarits de la sonde. Lève ``AcquisitionError`` si inexploitable."""
    if face_bytes is None and fingerprint_bytes is None:
        raise AcquisitionError(PROBE_MISSING, "no image provided")
    return Probe(
        face_template=face.extract_template(face_bytes) if face_bytes is not None else None,
        fingerprint_template=(
            fingerprint.extract_template(fingerprint_bytes)
            if fingerprint_bytes is not None
            else None
        ),
    )


def _load_references(db: Session, modality: Modality, deserialize, pseudonym: str | None):
    pseudonyms, templates = [], []
    for ps, _modality, plaintext in repository.iter_active_templates(
        db, modality=modality, pseudonym=pseudonym
    ):
        try:
            templates.append(deserialize(plaintext))
            pseudonyms.append(ps)
        except (TemplateError, ValueError):
            # Gabarit stocké corrompu : on l'ignore, sans casser toute la recherche.
            logger.warning("skipping invalid %s template for %s", modality.value, ps)
    return pseudonyms, templates


def score_probe(db: Session, probe: Probe, pseudonym: str | None = None) -> Scores:
    """Scores de la sonde contre les gabarits actifs (d'un sujet, ou de toute la galerie)."""
    scores: Scores = {}
    if probe.face_template is not None:
        names, refs = _load_references(db, Modality.FACE, face.deserialize_template, pseudonym)
        for name, value in zip(names, face.compare_many(probe.face_template, refs), strict=True):
            scores.setdefault(name, {})["face"] = value
    if probe.fingerprint_template is not None:
        names, refs = _load_references(
            db, Modality.FINGERPRINT, fingerprint.deserialize_template, pseudonym
        )
        for name, value in zip(names, fingerprint.compare_many(probe.fingerprint_template, refs), strict=True):
            scores.setdefault(name, {})["fingerprint"] = value
    return scores

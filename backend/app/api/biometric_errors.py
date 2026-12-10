"""Traduction des erreurs biométriques en réponses HTTP (contrat PLAN_M2).

- AcquisitionError -> 422 {"error": "acquisition_failed", "code": ..., "message": ...}
- ModelUnavailableError -> 503 générique
- TemplateError -> 500 générique (le détail reste dans les journaux serveur)

Le texte client vient de ``ACQUISITION_MESSAGES`` ; ``AcquisitionError.message`` (détail
technique) n'est JAMAIS renvoyé au client.
"""

import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.biometrics.errors import (
    FACE_BLURRY,
    FACE_DECODE_ERROR,
    FACE_LOW_CONFIDENCE,
    FACE_MULTIPLE,
    FACE_NONE,
    FACE_TOO_LARGE,
    FACE_TOO_SMALL,
    NO_COMPARABLE_TEMPLATE,
    PROBE_MISSING,
    AcquisitionError,
    ModelUnavailableError,
    TemplateError,
)

logger = logging.getLogger(__name__)

DEFAULT_MESSAGE = "Image non exploitable. Veuillez réacquérir l'image."

ACQUISITION_MESSAGES = {
    FACE_DECODE_ERROR: "Le fichier n'est pas une image JPEG ou PNG valide.",
    FACE_TOO_LARGE: "L'image est trop volumineuse (5 Mo maximum).",
    FACE_TOO_SMALL: "Le visage est trop petit. Rapprochez-vous de la caméra.",
    FACE_NONE: "Aucun visage détecté. Veuillez réacquérir l'image.",
    FACE_MULTIPLE: "Plusieurs visages détectés. Un seul visage doit être visible.",
    FACE_BLURRY: "L'image est floue. Veuillez réacquérir l'image.",
    FACE_LOW_CONFIDENCE: "Le visage n'est pas assez net pour être exploité.",
    "FP_DECODE_ERROR": "Le fichier n'est pas une image d'empreinte valide.",
    "FP_TOO_LARGE": "L'image d'empreinte est trop volumineuse (5 Mo maximum).",
    "FP_TOO_SMALL": "L'image d'empreinte est trop petite.",
    "FP_LOW_CONTRAST": "L'empreinte est trop peu contrastée. Veuillez réacquérir l'image.",
    "FP_TOO_FEW_MINUTIAE": "L'empreinte contient trop peu de détails exploitables.",
    PROBE_MISSING: "Fournissez au moins une image (visage ou empreinte).",
    NO_COMPARABLE_TEMPLATE: "Aucun gabarit comparable n'est enregistré pour ce sujet.",
}


async def acquisition_error_handler(request: Request, exc: AcquisitionError) -> JSONResponse:
    logger.info("acquisition failed on %s: %s (%s)", request.url.path, exc.code, exc.message)
    return JSONResponse(
        status_code=422,
        content={
            "error": "acquisition_failed",
            "code": exc.code,
            "message": ACQUISITION_MESSAGES.get(exc.code, DEFAULT_MESSAGE),
        },
    )


async def model_unavailable_handler(request: Request, exc: ModelUnavailableError) -> JSONResponse:
    logger.error("face model unavailable on %s: %s", request.url.path, exc.message)
    return JSONResponse(
        status_code=503,
        content={"error": "service_unavailable", "message": "Service temporairement indisponible."},
    )


async def template_error_handler(request: Request, exc: TemplateError) -> JSONResponse:
    logger.error("invalid template on %s: %s", request.url.path, exc.message)
    return JSONResponse(
        status_code=500,
        content={"error": "internal_error", "message": "Une erreur interne est survenue."},
    )


def register_biometric_handlers(app: FastAPI) -> None:
    app.add_exception_handler(AcquisitionError, acquisition_error_handler)  # type: ignore[arg-type]
    app.add_exception_handler(ModelUnavailableError, model_unavailable_handler)  # type: ignore[arg-type]
    app.add_exception_handler(TemplateError, template_error_handler)  # type: ignore[arg-type]

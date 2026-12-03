import logging

from fastapi import Request, status
from fastapi.responses import JSONResponse

logger = logging.getLogger(__name__)

class AppError(Exception):
    """Exception de base pour les erreurs métier."""
    def __init__(self, status_code: int, code: str, message: str):
        self.status_code = status_code
        self.code = code
        self.message = message
        super().__init__(self.message)

async def app_error_handler(request: Request, exc: AppError):
    """Gestionnaire pour nos erreurs métier connues."""
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": exc.code, "message": exc.message}
    )

async def unhandled_exception_handler(request: Request, exc: Exception):
    """
    Gestionnaire pour les erreurs inattendues (500).
    On ne renvoie JAMAIS de détails techniques au client.
    """
    # On log la vraie erreur côté serveur (masquée par notre filtre de logs)
    logger.error(f"Unhandled exception on {request.method} {request.url.path}: {exc}", exc_info=True)
    
    # On renvoie une erreur générique au client
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"error": "internal_error", "message": "Une erreur interne est survenue."}
    )
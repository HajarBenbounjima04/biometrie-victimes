from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi.errors import RateLimitExceeded

from app.api.biometric_errors import register_biometric_handlers
from app.api.routes.audit import router as audit_router
from app.api.routes.auth import router as auth_router
from app.api.routes.decisions import router as decisions_router
from app.api.routes.matching import router as matching_router
from app.api.routes.operators import router as operators_router
from app.api.routes.subjects import router as subjects_router
from app.core.config import get_settings
from app.core.db import init_db
from app.core.errors import AppError, app_error_handler, unhandled_exception_handler
from app.core.logging import setup_logging
from app.core.ratelimit import limiter, rate_limit_handler


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Code exécuté au démarrage
    init_db()
    yield
    # Code exécuté à l'arrêt (si besoin plus tard)

def create_app() -> FastAPI:
    setup_logging()
    settings = get_settings()
    
    app = FastAPI(
        title="Plateforme Biométrique Multimodale",
        description="Prototype académique - ENSET Mohammedia",
        version="1.0.0",
        docs_url="/docs" if settings.env != "production" else None,
        redoc_url=None,
        lifespan=lifespan
    )
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, rate_limit_handler)
    
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.add_exception_handler(AppError, app_error_handler)
    app.add_exception_handler(Exception, unhandled_exception_handler)
    register_biometric_handlers(app)

    @app.get("/health", tags=["system"])
    def health_check():
        """Endpoint de vérification de l'état du service."""
        return {"status": "ok"}
    
    app.include_router(auth_router)
    app.include_router(operators_router)
    app.include_router(audit_router)
    app.include_router(subjects_router)
    app.include_router(matching_router)
    app.include_router(decisions_router)

    return app

app = create_app()
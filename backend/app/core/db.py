from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy.orm import declarative_base, sessionmaker

from app.core.config import get_settings

settings = get_settings()

# Création automatique du dossier de la base de données s'il n'existe pas
if settings.database_url.startswith("sqlite"):
    db_path = settings.database_url.replace("sqlite:///", "")
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)

# Configuration spécifique pour SQLite (sécurité et concurrence)
connect_args = {}
if settings.database_url.startswith("sqlite"):
    connect_args = {"check_same_thread": False}

engine = create_engine(
    settings.database_url, 
    connect_args=connect_args
)

# Activation des PRAGMA de sécurité pour SQLite
@event.listens_for(engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    if settings.database_url.startswith("sqlite"):
        cursor = dbapi_connection.cursor()
        # Respect des clés étrangères
        cursor.execute("PRAGMA foreign_keys=ON")
        # Meilleure gestion des accès concurrents
        cursor.execute("PRAGMA journal_mode=WAL")
        # Écrasement des données supprimées (utile pour T10)
        cursor.execute("PRAGMA secure_delete=ON")
        cursor.close()

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

def get_session():
    """Dépendance FastAPI pour obtenir une session de base de données."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def init_db():
    """Crée les tables si elles n'existent pas."""
    # On importe les modèles ici pour qu'ils soient connus de Base
    from app.audit import models as _audit_models  # noqa: F401
    from app.storage import models as _storage_models  # noqa: F401

    Base.metadata.create_all(bind=engine)
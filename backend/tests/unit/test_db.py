import pytest
from sqlalchemy import text
from app.core.db import engine, get_session

def test_session_lifecycle():
    """Vérifie qu'on peut ouvrir une session et exécuter une requête."""
    session_gen = get_session()
    db = next(session_gen)
    
    # Requête basique pour tester la connexion
    result = db.execute(text("SELECT 1")).scalar()
    assert result == 1
    
    db.close()

def test_sqlite_pragmas():
    """Vérifie que nos réglages de sécurité SQLite sont actifs."""
    with engine.connect() as conn:
        # Vérifier les clés étrangères
        fk = conn.execute(text("PRAGMA foreign_keys")).scalar()
        assert fk == 1
        
        # Vérifier secure_delete
        sd = conn.execute(text("PRAGMA secure_delete")).scalar()
        assert sd == 1

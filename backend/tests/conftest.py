import pytest
import os
import secrets
from app.core.config import get_settings

@pytest.fixture(autouse=True)
def setup_test_env(monkeypatch):
    """Configure l'environnement pour tous les tests."""
    # On force le mode test
    monkeypatch.setattr(get_settings(), "env", "test")
    
    # On génère des clés factices en mémoire pour les tests (pas de vrais fichiers)
    monkeypatch.setattr(get_settings(), "kek_path", "test")
    monkeypatch.setattr(get_settings(), "jwt_secret_path", "test")
    monkeypatch.setattr(get_settings(), "pseudo_key_path", "test")
    monkeypatch.setattr(get_settings(), "decision_key_path", "test")
    
    # On s'assure que le gestionnaire de clés est réinitialisé pour chaque test
    from app.core.keys import get_keys
    get_keys.cache_clear()

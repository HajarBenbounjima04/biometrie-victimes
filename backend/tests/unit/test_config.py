import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_default_settings():
    """Vérifie que les valeurs par défaut sont bien chargées."""
    settings = Settings()
    assert settings.env == "development"
    assert settings.access_ttl_min == 15
    assert settings.allowed_origins == ["https://localhost:8443"]

def test_wildcard_origins_rejected_in_production():
    """Vérifie que le '*' est refusé si on n'est pas en mode test."""
    with pytest.raises(ValidationError) as excinfo:
        Settings(env="production", allowed_origins=["*"])
    assert "L'utilisation de '*' dans allowed_origins est interdite" in str(excinfo.value)

def test_wildcard_origins_allowed_in_test():
    """Vérifie que le '*' est accepté en mode test (pour faciliter les tests d'intégration)."""
    settings = Settings(env="test", allowed_origins=["*"])
    assert settings.allowed_origins == ["*"]
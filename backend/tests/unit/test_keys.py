import pytest
import os
from app.core.keys import KeyManager, get_keys
from app.core.config import get_settings

def test_keys_loading_in_test_env(monkeypatch):
    # On force l'environnement en "test" pour que le KeyManager génère des clés éphémères
    monkeypatch.setattr(get_settings(), "env", "test")
    
    km = KeyManager()
    assert len(km.kek) == 32
    assert len(km.jwt_secret) == 32
    assert len(km.pseudo_key) == 32
    assert len(km.decision_key) == 32
    assert km.kek != km.jwt_secret

def test_missing_key_raises_error(monkeypatch):
    # On simule un environnement de dev (pas test) et un fichier absent
    monkeypatch.setattr(get_settings(), "env", "development")
    monkeypatch.setattr(get_settings(), "kek_path", "/chemin/inexistant/kek.key")
    with pytest.raises(FileNotFoundError):
        KeyManager()
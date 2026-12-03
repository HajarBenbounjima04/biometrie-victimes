from fastapi.testclient import TestClient
from app.main import app
from app.core.db import init_db
import pytest

client = TestClient(app)

@pytest.fixture(autouse=True)
def setup_db():
    """Initialise la base de données avant ce test."""
    init_db()
    yield

def test_login_rate_limit():
    # On fait 10 requêtes (la limite)
    for _ in range(10):
        response = client.post("/auth/login", json={"username": "test", "password": "test"})
        # On s'attend à un 401 (mauvais identifiants), pas à un 429
        assert response.status_code in [401, 422]
        
    # La 11ème requête doit être bloquée par le rate limiter
    response = client.post("/auth/login", json={"username": "test", "password": "test"})
    assert response.status_code == 429
    assert "Rate limit exceeded" in response.text
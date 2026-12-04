import pytest
from fastapi.testclient import TestClient

from app.core.db import init_db
from app.core.ratelimit import limiter
from app.main import app

client = TestClient(app)

@pytest.fixture(autouse=True)
def setup_db():
    """Initialise la base de données et réinitialise le rate limiter."""
    init_db()
    limiter.reset() # <-- LA LIGNE IMPORTANTE
    yield
    limiter.reset()

def test_login_rate_limit():
    # On fait 10 requêtes (la limite)
    for _ in range(10):
        response = client.post("/auth/login", json={"username": "test", "password": "test"})
        assert response.status_code in [401, 422]
        
    # La 11ème requête doit être bloquée
    response = client.post("/auth/login", json={"username": "test", "password": "test"})
    assert response.status_code == 429
    assert "Rate limit exceeded" in response.text
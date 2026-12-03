from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)

def test_health_check():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    # On vérifie qu'on ne renvoie pas d'infos techniques
    assert "version" not in response.json()

def test_cors_allowed_origin():
    # L'origine par défaut (dans config.py) est https://localhost:8443
    response = client.get("/health", headers={"Origin": "https://localhost:8443"})
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "https://localhost:8443"

def test_cors_blocked_origin():
    response = client.get("/health", headers={"Origin": "https://evil.com"})
    assert response.status_code == 200 # La requête passe, mais CORS bloque côté navigateur
    # En backend, FastAPI renvoie juste l'absence d'en-tête CORS
    assert "access-control-allow-origin" not in response.headers
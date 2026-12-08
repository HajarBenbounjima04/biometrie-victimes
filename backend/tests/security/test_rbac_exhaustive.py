import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import app
from app.storage.models import Role

client = TestClient(app)

# Liste des routes critiques et des rôles autorisés
ROUTES_TO_TEST = [
    ("POST", "/operators/", [Role.ADMIN]),
    ("PATCH", "/operators/123/status", [Role.ADMIN]),
    ("POST", "/subjects/", [Role.ENROLLER]), # M2 a créé cette route
    #("POST", "/verify", [Role.IDENTIFIER]),   # M2 a créé cette route
    #("GET", "/audit", [Role.AUDITOR]),        # M4 a créé cette route
]

@pytest.mark.parametrize("method, path, allowed_roles", ROUTES_TO_TEST)
def test_rbac_exhaustive(operators, method, path, allowed_roles, monkeypatch):
    # On désactive le challenge pour tester uniquement le RBAC
    monkeypatch.setattr(get_settings(), "env", "test")
    monkeypatch.setattr(get_settings(), "challenge_stub", True)
    
    for role, headers in operators.items():
        response = client.request(method, path, headers=headers, json={})
        
        if role in [r.value for r in allowed_roles]:
            # Si le rôle est autorisé, on ne doit PAS avoir 403
            # (on peut avoir 400, 422 ou 200 selon la validation des données)
            assert response.status_code != 403, f"{role} ne devrait pas être bloqué sur {method} {path}"
        else:
            # Si le rôle n'est pas autorisé, on DOIT avoir 403
            assert response.status_code == 403, f"{role} aurait dû être bloqué sur {method} {path}"

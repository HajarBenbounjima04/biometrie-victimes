# Liste des routes qui nécessitent un défi cryptographique.
# Basé sur le plan T12.5.
CHALLENGE_REQUIRED_PATHS = [
    ("POST", "/subjects"),
    ("PUT", "/subjects/{pseudonym}"),
    ("DELETE", "/subjects/{pseudonym}"),
    ("POST", "/verify"),
    ("POST", "/identify"),
    ("POST", "/decisions/{id}/validate"),
    ("POST", "/operators"),
    ("PATCH", "/operators/{id}/status"),
]

def requires_challenge(method: str, path: str) -> bool:
    """Vérifie si une route nécessite un défi (exemption pour /pubkey)."""
    if path.endswith("/pubkey"):
        return False
    
    for m, p in CHALLENGE_REQUIRED_PATHS:
        # Simplification : on regarde le début du chemin pour le matching
        # (ex: /operators/123/status commence par /operators)
        if m == method and path.startswith(p.split("{")[0]):
            return True
    return False

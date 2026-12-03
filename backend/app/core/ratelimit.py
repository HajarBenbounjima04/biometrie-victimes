from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded

# Création du limiteur basé sur l'IP distante
limiter = Limiter(key_func=get_remote_address)

# On prépare le gestionnaire d'erreur (pour renvoyer 429)
def rate_limit_handler(request, exc):
    return _rate_limit_exceeded_handler(request, exc)

import secrets

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHash, VerificationError, VerifyMismatchError

# Instance globale du hasher Argon2id
ph = PasswordHasher()

# On génère un hash factice au démarrage pour l'anti-énumération
DUMMY_HASH = ph.hash(secrets.token_urlsafe(32))

def hash_password(password: str) -> str:
    """Hache le mot de passe avec Argon2id."""
    if not (12 <= len(password) <= 128):
        raise ValueError("Le mot de passe doit contenir entre 12 et 128 caractères.")
    return ph.hash(password)

def verify_password(password: str, hashed_password: str) -> bool:
    """Vérifie le mot de passe. Renvoie False en cas d'échec."""
    try:
        return ph.verify(hashed_password, password)
    except (VerifyMismatchError, VerificationError, InvalidHash):
        return False

def needs_rehash(hashed_password: str) -> bool:
    """Indique si le hash doit être recalculé (changement de paramètres)."""
    return ph.check_needs_rehash(hashed_password)

def verify_dummy_password(password: str) -> bool:
    """
    Effectue une vérification factice pour égaliser le temps de réponse
    si l'utilisateur n'existe pas (anti-énumération).
    """
    try:
        return ph.verify(DUMMY_HASH, password)
    except (VerifyMismatchError, VerificationError, InvalidHash):
        return False

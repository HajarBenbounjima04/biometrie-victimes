import base64
import hashlib
import hmac
import uuid

from app.core.keys import get_keys


def make_pseudonym(subject_uuid: uuid.UUID) -> str:
    """
    Génère un pseudonyme au format "P-" suivi de 16 caractères base32.
    Utilise HMAC-SHA256 avec la clé dédiée (pseudo_key).
    """
    key = get_keys().pseudo_key
    
    # Conversion de l'UUID en bytes
    msg = str(subject_uuid).encode("utf-8")
    
    # Calcul du HMAC
    h = hmac.new(key, msg, hashlib.sha256).digest()
    
    # Encodage en base32, suppression du padding '=', et on garde les 16 premiers caractères
    b32 = base64.b32encode(h).decode("utf-8").rstrip("=")
    
    return f"P-{b32[:16]}"

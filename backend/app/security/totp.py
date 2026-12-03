import time

import pyotp
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from app.core.aead import aead_decrypt, aead_encrypt
from app.core.keys import get_keys


def _derive_totp_key() -> bytes:
    """Dérive une clé spécifique pour le TOTP à partir de la KEK."""
    kek = get_keys().kek
    hkdf = HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=None,
        info=b"totp",
    )
    return hkdf.derive(kek)

def generate_totp_secret() -> str:
    """Génère un nouveau secret TOTP (base32)."""
    return pyotp.random_base32()

def get_provisioning_uri(secret: str, username: str) -> str:
    """Génère l'URI pour le QR Code (Google Authenticator, etc)."""
    return pyotp.totp.TOTP(secret).provisioning_uri(name=username, issuer_name="Biometrie-Victimes")

def encrypt_totp_secret(secret: str) -> str:
    """Chiffre le secret TOTP avec la clé dérivée."""
    key = _derive_totp_key()
    encrypted_blob = aead_encrypt(key, secret.encode("utf-8"))
    return encrypted_blob.hex()

def decrypt_totp_secret(encrypted_secret_hex: str) -> str:
    """Déchiffre le secret TOTP."""
    key = _derive_totp_key()
    blob = bytes.fromhex(encrypted_secret_hex)
    decrypted_bytes = aead_decrypt(key, blob)
    return decrypted_bytes.decode("utf-8")

def verify_totp_code(encrypted_secret_hex: str, code: str, last_step: int = None) -> tuple[bool, int]:
    """
    Vérifie le code TOTP.
    Retourne (est_valide, step_actuel).
    Tolérance d'une fenêtre (30s avant/après).
    """
    secret = decrypt_totp_secret(encrypted_secret_hex)
    totp = pyotp.TOTP(secret)
    
    # On vérifie avec une tolérance de 1 période (30 secondes)
    is_valid = totp.verify(code, valid_window=1)
    
    if not is_valid:
        return False, last_step
        
    # Calcul du step actuel pour empêcher le rejeu
    current_step = int(time.time() // totp.interval)
    
    if last_step is not None and current_step <= last_step:
        # Le code a déjà été utilisé (rejeu détecté)
        return False, last_step
        
    return True, current_step
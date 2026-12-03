import os

from cryptography.hazmat.primitives.ciphers.aead import AESGCM


def aead_encrypt(key: bytes, plaintext: bytes, aad: bytes = None) -> bytes:
    """
    Chiffre avec AES-256-GCM.
    Retourne : nonce (12 octets) || ciphertext || tag (16 octets)
    """
    if len(key) != 32:
        raise ValueError("La clé doit faire 32 octets (256 bits).")
    
    aesgcm = AESGCM(key)
    nonce = os.urandom(12) # Nonce aléatoire de 96 bits (standard GCM)
    
    # AESGCM.encrypt retourne ciphertext + tag
    ct_and_tag = aesgcm.encrypt(nonce, plaintext, aad)
    
    return nonce + ct_and_tag

def aead_decrypt(key: bytes, blob: bytes, aad: bytes = None) -> bytes:
    """
    Déchiffre un blob généré par aead_encrypt.
    Lève une exception cryptography.exceptions.InvalidTag si altéré ou mauvaise clé.
    """
    if len(key) != 32:
        raise ValueError("La clé doit faire 32 octets (256 bits).")
    
    if len(blob) < 12:
        raise ValueError("Blob trop court pour contenir un nonce.")
        
    nonce = blob[:12]
    ct_and_tag = blob[12:]
    
    aesgcm = AESGCM(key)
    return aesgcm.decrypt(nonce, ct_and_tag, aad)
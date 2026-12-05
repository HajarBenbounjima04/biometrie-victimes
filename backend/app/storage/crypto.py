from dataclasses import dataclass

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.core.aead import aead_decrypt, aead_encrypt
from app.core.keys import get_keys


@dataclass
class EncryptedBlob:
    ciphertext: bytes
    wrapped_dek: bytes

def encrypt_template(plaintext: bytes, aad: bytes) -> EncryptedBlob:
    """
    Chiffre un gabarit avec une DEK aléatoire, puis chiffre la DEK avec la KEK.
    """
    kek = get_keys().kek
    
    # 1. Générer une DEK (Data Encryption Key) de 256 bits
    dek = AESGCM.generate_key(bit_length=256)
    
    # 2. Chiffrer le gabarit avec la DEK et l'AAD
    ciphertext = aead_encrypt(dek, plaintext, aad)
    
    # 3. Chiffrer la DEK avec la KEK (pas besoin d'AAD ici)
    wrapped_dek = aead_encrypt(kek, dek)
    
    return EncryptedBlob(ciphertext=ciphertext, wrapped_dek=wrapped_dek)

def decrypt_template(blob: EncryptedBlob, aad: bytes) -> bytes:
    """
    Déchiffre la DEK avec la KEK, puis déchiffre le gabarit avec la DEK.
    """
    kek = get_keys().kek
    
    # 1. Déchiffrer la DEK
    dek = aead_decrypt(kek, blob.wrapped_dek)
    
    # 2. Déchiffrer le gabarit
    plaintext = aead_decrypt(dek, blob.ciphertext, aad)
    
    return plaintext

import pytest
import os
from cryptography.exceptions import InvalidTag
from app.storage.crypto import encrypt_template, decrypt_template, EncryptedBlob

def test_encrypt_decrypt_roundtrip():
    plaintext = b"Template secret (embedding 512-d)"
    aad = b"P-123|face|1"
    
    blob = encrypt_template(plaintext, aad)
    assert isinstance(blob, EncryptedBlob)
    
    decrypted = decrypt_template(blob, aad)
    assert decrypted == plaintext

def test_wrong_aad_fails():
    plaintext = b"Template secret"
    aad = b"P-123|face|1"
    
    blob = encrypt_template(plaintext, aad)
    
    # On essaie de déchiffrer avec un autre AAD (ex: autre sujet)
    with pytest.raises(InvalidTag):
        decrypt_template(blob, b"P-999|face|1")

def test_tampered_ciphertext_fails():
    plaintext = b"Template secret"
    aad = b"P-123|face|1"
    
    blob = encrypt_template(plaintext, aad)
    # On altère le chiffré
    tampered = bytearray(blob.ciphertext)
    tampered[-1] ^= 1
    
    tampered_blob = EncryptedBlob(ciphertext=bytes(tampered), wrapped_dek=blob.wrapped_dek)
    
    with pytest.raises(InvalidTag):
        decrypt_template(tampered_blob, aad)

def test_unique_ciphertexts():
    plaintext = b"Meme template"
    aad = b"P-123|face|1"
    
    blob1 = encrypt_template(plaintext, aad)
    blob2 = encrypt_template(plaintext, aad)
    
    # Les chiffrés doivent être différents (car DEK et nonces aléatoires)
    assert blob1.ciphertext != blob2.ciphertext
    assert blob1.wrapped_dek != blob2.wrapped_dek

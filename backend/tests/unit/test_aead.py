import os

import pytest
from cryptography.exceptions import InvalidTag

from app.core.aead import aead_decrypt, aead_encrypt


@pytest.fixture
def key():
    return os.urandom(32)

def test_encrypt_decrypt_roundtrip(key):
    plaintext = b"Donnees secretes de la victime"
    aad = b"P-123|face|1"
    
    blob = aead_encrypt(key, plaintext, aad)
    decrypted = aead_decrypt(key, blob, aad)
    
    assert decrypted == plaintext
    assert len(blob) == 12 + len(plaintext) + 16 # nonce + ct + tag

def test_tampered_blob_fails(key):
    plaintext = b"Donnees secretes"
    blob = bytearray(aead_encrypt(key, plaintext))
    
    # On altère un octet au hasard dans le ciphertext
    blob[-1] ^= 1 
    
    with pytest.raises(InvalidTag):
        aead_decrypt(key, bytes(blob))

def test_wrong_key_fails(key):
    plaintext = b"Donnees secretes"
    blob = aead_encrypt(key, plaintext)
    
    wrong_key = os.urandom(32)
    with pytest.raises(InvalidTag):
        aead_decrypt(wrong_key, blob)

def test_wrong_aad_fails(key):
    plaintext = b"Donnees secretes"
    blob = aead_encrypt(key, plaintext, aad=b"P-123|face|1")
    
    with pytest.raises(InvalidTag):
        aead_decrypt(key, blob, aad=b"P-456|face|1")

def test_unique_nonces(key):
    plaintext = b"Meme texte"
    nonces = set()
    
    for _ in range(1000):
        blob = aead_encrypt(key, plaintext)
        nonce = blob[:12]
        nonces.add(nonce)
        
    assert len(nonces) == 1000
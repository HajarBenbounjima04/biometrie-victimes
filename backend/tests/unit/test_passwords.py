import pytest

from app.security.passwords import (
    hash_password,
    needs_rehash,
    verify_dummy_password,
    verify_password,
)


def test_hash_and_verify():
    password = "SuperSecret123!"
    hashed = hash_password(password)
    
    assert hashed != password
    assert verify_password(password, hashed) is True
    assert verify_password("WrongPassword123", hashed) is False

def test_password_too_short():
    with pytest.raises(ValueError):
        hash_password("Court123")

def test_password_too_long():
    with pytest.raises(ValueError):
        hash_password("A" * 129)

def test_different_hashes_for_same_password():
    password = "SuperSecret123!"
    hash1 = hash_password(password)
    hash2 = hash_password(password)
    
    assert hash1 != hash2 # Le sel (salt) doit rendre les hashs différents

def test_dummy_verification():
    # Doit toujours renvoyer False, mais sans lever d'exception
    assert verify_dummy_password("AnyPassword123") is False

def test_needs_rehash():
    password = "SuperSecret123!"
    hashed = hash_password(password)
    # Par défaut, un nouveau hash ne nécessite pas de rehash
    assert needs_rehash(hashed) is False

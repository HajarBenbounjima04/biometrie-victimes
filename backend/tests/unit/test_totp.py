import pytest
import pyotp
import time
from unittest.mock import patch
from app.security.totp import (
    generate_totp_secret, encrypt_totp_secret, decrypt_totp_secret, 
    verify_totp_code, get_provisioning_uri
)

def test_totp_encryption_roundtrip():
    secret = generate_totp_secret()
    encrypted = encrypt_totp_secret(secret)
    
    assert encrypted != secret
    assert decrypt_totp_secret(encrypted) == secret

def test_verify_valid_totp():
    secret = generate_totp_secret()
    encrypted = encrypt_totp_secret(secret)
    
    totp = pyotp.TOTP(secret)
    code = totp.now()
    
    is_valid, step = verify_totp_code(encrypted, code)
    assert is_valid is True
    assert step > 0

def test_verify_invalid_totp():
    secret = generate_totp_secret()
    encrypted = encrypt_totp_secret(secret)
    
    is_valid, step = verify_totp_code(encrypted, "000000")
    assert is_valid is False

def test_totp_replay_protection():
    secret = generate_totp_secret()
    encrypted = encrypt_totp_secret(secret)
    
    totp = pyotp.TOTP(secret)
    code = totp.now()
    
    # Première utilisation : OK
    is_valid, step = verify_totp_code(encrypted, code)
    assert is_valid is True
    
    # Deuxième utilisation du même code : REJETÉ
    is_valid2, _ = verify_totp_code(encrypted, code, last_step=step)
    assert is_valid2 is False

def test_provisioning_uri():
    secret = generate_totp_secret()
    uri = get_provisioning_uri(secret, "admin")
    assert uri.startswith("otpauth://totp/")
    assert "admin" in uri

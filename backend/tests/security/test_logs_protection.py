import logging
from app.core.logging import SensitiveDataFilter

def test_logs_mask_sensitive_data():
    """Vérifie que le filtre masque les secrets dans les logs."""
    filter = SensitiveDataFilter()
    
    # On simule des logs contenant des secrets
    test_cases = [
        ("Password is super_secret_123", "super_secret_123"),
        ("Token: eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9", "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9"),
        ("secret='my_kek_key'", "my_kek_key"),
    ]
    
    for msg, secret in test_cases:
        record = logging.LogRecord(
            name="test", level=logging.INFO, pathname="", lineno=0,
            msg=msg, args=(), exc_info=None
        )
        filter.filter(record)
        assert secret not in record.msg
        assert "[REDACTED]" in record.msg

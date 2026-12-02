import logging
import pytest
from app.core.errors import AppError, app_error_handler
from app.core.logging import SensitiveDataFilter

def test_sensitive_data_filter_masks_values():
    filter = SensitiveDataFilter()
    
    # On simule un log contenant un mot de passe
    record = logging.LogRecord(
        name="test", level=logging.INFO, pathname="", lineno=0,
        msg="Connexion avec password='super_secret_123'",
        args=(), exc_info=None
    )
    
    filter.filter(record)
    
    # La valeur ne doit plus être visible
    assert "super_secret_123" not in record.msg
    assert "[REDACTED]" in record.msg

def test_app_error_structure():
    exc = AppError(status_code=400, code="invalid_input", message="Le format est incorrect.")
    assert exc.status_code == 400
    assert exc.code == "invalid_input"
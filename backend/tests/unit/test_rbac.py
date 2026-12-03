import pytest
from app.security.rbac import has_permission
from app.storage.models import Role

def test_admin_permissions():
    assert has_permission(Role.ADMIN, "create_operator") is True
    assert has_permission(Role.ADMIN, "verify_1to1") is False # Admin ne fait pas d'identification

def test_identifier_permissions():
    assert has_permission(Role.IDENTIFIER, "verify_1to1") is True
    assert has_permission(Role.IDENTIFIER, "create_operator") is False

def test_auditor_permissions():
    assert has_permission(Role.AUDITOR, "read_audit") is True
    assert has_permission(Role.AUDITOR, "enroll_subject") is False

def test_unknown_action_defaults_to_false():
    assert has_permission(Role.ADMIN, "action_qui_nexiste_pas") is False

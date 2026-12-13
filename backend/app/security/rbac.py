from app.storage.models import Role

# Table centrale des permissions (basée sur PROJECT_CONTEXT.md §7)
PERMISSIONS = {
    "create_operator": [Role.ADMIN],
    "change_operator_status": [Role.ADMIN],
    "register_pubkey": [Role.ADMIN, Role.ENROLLER],
    "read_operators": [Role.ADMIN],
    "enroll_subject": [Role.ENROLLER],
    "revoke_subject": [Role.ADMIN],
    "delete_subject": [Role.ADMIN],
    "read_subject_meta": [Role.ADMIN, Role.ENROLLER, Role.AUDITOR],
    "verify_1to1": [Role.IDENTIFIER],
    "identify_1toN": [Role.IDENTIFIER],
    "validate_decision": [Role.IDENTIFIER],
    "read_audit": [Role.AUDITOR],
    "config_thresholds": [Role.ADMIN]
}

def has_permission(role: Role, action: str) -> bool:
    """Vérifie si un rôle a la permission pour une action donnée (refus par défaut)."""
    allowed_roles = PERMISSIONS.get(action, [])
    return role in allowed_roles

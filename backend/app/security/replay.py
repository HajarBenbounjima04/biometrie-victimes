from datetime import datetime, timezone
from sqlalchemy.orm import Session
from sqlalchemy import update
from app.storage.models import Nonce
from app.core.audit_port import record
from fastapi import HTTPException

def consume_nonce(session: Session, operator_id: str, nonce_value: str) -> bool:
    """
    Consomme un nonce de manière atomique.
    Retourne True si succès, lève une HTTPException sinon.
    """
    now = datetime.now(timezone.utc)

    # Requête SQL atomique : on ne met à jour que si le nonce est valide et non utilisé
    stmt = (
        update(Nonce)
        .where(
            Nonce.value == nonce_value,
            Nonce.operator_id == operator_id,
            Nonce.used == False,
            Nonce.expires_at > now
        )
        .values(used=True)
    )
    
    result = session.execute(stmt)
    session.commit()

    if result.rowcount == 1:
        return True

    # Si rowcount == 0, on doit savoir pourquoi pour le log (rejeu ou invalide)
    existing = session.query(Nonce).filter(
        Nonce.value == nonce_value,
        Nonce.operator_id == operator_id
    ).first()

    if existing and existing.used:
        record("REPLAY_REJECTED", actor=operator_id, result="failure", details={"nonce": nonce_value})
        raise HTTPException(status_code=409, detail="Nonce déjà utilisé (rejeu détecté).")
    else:
        record("SIGNATURE_INVALID", actor=operator_id, result="failure", details={"reason": "nonce_invalid_or_expired"})
        raise HTTPException(status_code=401, detail="Nonce invalide ou expiré.")

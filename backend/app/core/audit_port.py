"""Point d'entrée unique des routes M1/M2/M3 vers le journal d'audit chaîné (T11).

``record`` écrit l'événement dans la chaîne (``audit.service.append_event``) avec sa propre
session courte, validée et commitée immédiatement : l'audit ne dépend donc pas de la
transaction de la requête. Une erreur d'audit (action hors catalogue, base indisponible) est
journalisée puis relancée : on ne laisse pas passer silencieusement une action non tracée.
"""

import logging

logger = logging.getLogger(__name__)


def record(
    event: str,
    actor: str = None,
    target: str = None,
    result: str = "success",
    details: dict = None,
):
    """Enregistre un événement d'audit dans la chaîne (et dans le journal technique)."""
    # Imports locaux : évite un cycle core -> audit -> core au chargement de l'application.
    from app.audit.service import append_event
    from app.core.db import SessionLocal

    logger.info("AUDIT: event=%s actor=%s target=%s result=%s", event, actor, target, result)
    try:
        with SessionLocal() as session:
            append_event(
                session,
                actor=actor,
                action=event,
                target=target,
                result=result,
                details=details,
                commit=True,
            )
    except Exception:
        logger.exception("AUDIT: échec d'écriture dans la chaîne (event=%s)", event)
        raise

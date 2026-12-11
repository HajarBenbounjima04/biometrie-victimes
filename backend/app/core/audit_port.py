import logging

logger = logging.getLogger(__name__)

def record(event: str, actor: str = None, target: str = None, result: str = "success", details: dict = None):
    """
    Enregistre un événement d'audit.
    Pour l'instant, écrit dans le journal technique.
    Sera remplacé par audit.service.append_event (M4) en T11.
    """
    log_entry = {
        "event": event,
        "actor": actor,
        "target": target,
        "result": result,
        "details": details or {}
    }
    logger.info(f"AUDIT: {log_entry}")

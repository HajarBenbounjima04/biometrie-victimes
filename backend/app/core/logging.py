import logging
import re

# Liste des mots-clés à masquer dans les logs
SENSITIVE_KEYS = ["password", "token", "secret", "template", "embedding", "image", "signature"]

class SensitiveDataFilter(logging.Filter):
    def filter(self, record):
        # On transforme le message en chaîne pour le nettoyer
        msg = str(record.msg)
        
        # On remplace les valeurs sensibles par [REDACTED]
        for key in SENSITIVE_KEYS:
            # Cherche des patterns comme key="valeur" ou key='valeur' ou key=valeur
            pattern = re.compile(rf'({key}[\'"]?\s*[=:]\s*[\'"]?)([^\s\'"]+)', re.IGNORECASE)
            msg = pattern.sub(r'\1[REDACTED]', msg)
            
        record.msg = msg
        return True

def setup_logging():
    """Configure le logger global de l'application."""
    # Format structuré basique
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )
    
    # On ajoute notre filtre de masquage à tous les loggers
    logger = logging.getLogger()
    for handler in logger.handlers:
        handler.addFilter(SensitiveDataFilter())
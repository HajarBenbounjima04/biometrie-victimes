import logging
import re

# Liste des mots-clés à masquer dans les logs
SENSITIVE_KEYS = ["password", "token", "secret", "template", "embedding", "image", "signature"]

class SensitiveDataFilter(logging.Filter):
    def filter(self, record):
        # On transforme le message en chaîne pour le nettoyer
        msg = str(record.msg)
        
        for key in SENSITIVE_KEYS:
            # 1. Patterns classiques : key=valeur, key: valeur, key='valeur'
            pattern1 = re.compile(rf'({key}[\'"]?\s*[=:]\s*[\'"]?)([^\s\'"]+)', re.IGNORECASE)
            msg = pattern1.sub(r'\1[REDACTED]', msg)
            
            # 2. Pattern "key is valeur"
            pattern2 = re.compile(rf'({key}\s+is\s+)(\S+)', re.IGNORECASE)
            msg = pattern2.sub(r'\1[REDACTED]', msg)
            
            # 3. Pattern "key valeur" (juste un espace)
            pattern3 = re.compile(rf'({key}\s+)(\S+)', re.IGNORECASE)
            msg = pattern3.sub(r'\1[REDACTED]', msg)
            
        record.msg = msg
        return True

def setup_logging():
    """Configure le logger global de l'application."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )
    
    logger = logging.getLogger()
    for handler in logger.handlers:
        handler.addFilter(SensitiveDataFilter())

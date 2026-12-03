import os
from functools import lru_cache
from pathlib import Path

from app.core.config import get_settings


class KeyManager:
    def __init__(self):
        settings = get_settings()
        
        # On s'assure que les chemins sont absolus par rapport à la racine du projet
        root_dir = Path(__file__).resolve().parent.parent.parent.parent
        
        self.kek = self._load_key(root_dir / settings.kek_path, "KEK", 32)
        self.jwt_secret = self._load_key(root_dir / settings.jwt_secret_path, "JWT_SECRET", 32)
        self.pseudo_key = self._load_key(root_dir / settings.pseudo_key_path, "PSEUDO_KEY", 32)
        self.decision_key = self._load_key(root_dir / settings.decision_key_path, "DECISION_KEY", 32)

        keys_set = {self.kek, self.jwt_secret, self.pseudo_key, self.decision_key}
        if len(keys_set) < 4:
            raise ValueError("ERREUR CRITIQUE: Les 4 clés doivent être distinctes !")

    def _load_key(self, path: Path, key_name: str, min_length: int) -> bytes:
        settings = get_settings()
        # Si on est en test, on génère à la volée
        if settings.env == "test":
            import secrets
            return secrets.token_bytes(32)

        if not path.exists():
            raise FileNotFoundError(f"Clé manquante : {path} ({key_name})")
        
        with open(path, "rb") as f:
            key = f.read()
            
        if len(key) < min_length:
            raise ValueError(f"Clé trop courte : {key_name} (attendu {min_length} octets, lu {len(key)})")
            
        if os.name == 'posix' and (os.stat(path).st_mode & 0o077):
            print(f"⚠️ ATTENTION: La clé {key_name} est lisible par d'autres utilisateurs.")

        return key

@lru_cache
def get_keys() -> KeyManager:
    return KeyManager()
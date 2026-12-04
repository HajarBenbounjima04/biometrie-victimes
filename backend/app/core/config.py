from functools import lru_cache
from typing import List

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Environnement
    env: str = "development"
    challenge_stub: bool = True
    
    # Base de données
    database_url: str = "sqlite:///./data/biometric.db"

    # Chemins des clés (T05.2)
    kek_path: str = "secrets/dev/kek.key"
    jwt_secret_path: str = "secrets/dev/jwt.key"
    pseudo_key_path: str = "secrets/dev/pseudo.key"
    decision_key_path: str = "secrets/dev/decision.key"

    # CORS
    allowed_origins: List[str] = ["https://localhost:8443"]

    # Durées (en minutes/secondes)
    access_ttl_min: int = 15
    refresh_ttl_h: int = 8
    pre_token_ttl_min: int = 5
    nonce_ttl_s: int = 60
    max_failed_logins: int = 5
    lockout_min: int = 15

    # Configuration pour lire le fichier .env (ignoré s'il n'y en a pas)
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    @field_validator("allowed_origins")
    @classmethod
    def check_wildcard_origins(cls, v: List[str], info) -> List[str]:
        # On refuse le wildcard "*" en dehors du mode test
        env = info.data.get("env", "development")
        if "*" in v and env != "test":
            raise ValueError("L'utilisation de '*' dans allowed_origins est interdite hors environnement de test.")
        return v

@lru_cache
def get_settings() -> Settings:
    """Retourne l'instance unique des paramètres (mise en cache)."""
    return Settings()
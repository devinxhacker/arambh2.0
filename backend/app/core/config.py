"""
Arambh Backend — Configuration (Pydantic BaseSettings)
"""
from pydantic_settings import BaseSettings
from pydantic import Field, field_validator
from typing import List, Optional
from functools import lru_cache


class Settings(BaseSettings):
    # App
    APP_NAME: str = "Arambh API"
    DEBUG: bool = False
    VERSION: str = "1.0.0"

    # MongoDB
    MONGODB_URL: str
    MONGODB_DB_NAME: str = "arambh"

    # Redis
    REDIS_URL: str = "redis://localhost:6379"
    REDIS_TTL: int = 3600

    # Qdrant
    QDRANT_URL: str = "http://localhost:6333"
    QDRANT_COLLECTION_NAME: str = "arambh_docs"

    # JWT
    JWT_SECRET_KEY: str
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    JWT_REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # Google OAuth
    GOOGLE_CLIENT_ID: Optional[str] = None
    GOOGLE_CLIENT_SECRET: Optional[str] = None
    GOOGLE_REDIRECT_URI: str = "http://localhost:3000/auth/callback"

    # AI Services
    AI_SERVICE_URL: str = "http://ai-services:8001"
    CRAWLER_SERVICE_URL: str = "http://crawler:8002"

    # File Upload
    UPLOAD_DIR: str = "./uploads"
    MAX_FILE_SIZE_MB: int = 50
    # Stored as plain string in .env (e.g. pdf,docx,txt,csv) — parsed below
    ALLOWED_FILE_TYPES: str = "pdf,docx,txt,csv"

    # CORS — stored as plain string, parsed below
    ALLOWED_ORIGINS: str = "http://localhost:3000,http://localhost:80"

    # Logging
    LOG_LEVEL: str = "INFO"

    # Features
    ENABLE_SPEECH_INPUT: bool = False
    ENABLE_MULTILINGUAL: bool = True
    ENABLE_GOOGLE_OAUTH: bool = False
    ENABLE_EVALUATION: bool = True

    model_config = {
        "env_file": (".env", "../.env"),
        "env_file_encoding": "utf-8",
        "case_sensitive": True,
        "extra": "ignore",
    }

    # ── helpers to get parsed lists ──────────────────────────────────────────

    def get_allowed_file_types(self) -> List[str]:
        """Parse ALLOWED_FILE_TYPES — accepts 'pdf,docx' or '["pdf","docx"]'."""
        return _parse_list(self.ALLOWED_FILE_TYPES)

    def get_allowed_origins(self) -> List[str]:
        """Parse ALLOWED_ORIGINS — accepts comma string or JSON array."""
        return _parse_list(self.ALLOWED_ORIGINS)


def _parse_list(value: str) -> List[str]:
    """Parse 'a,b,c' or '["a","b","c"]' into ['a', 'b', 'c']."""
    if not value:
        return []
    value = value.strip()
    if value.startswith("["):
        import json
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            pass
    return [item.strip() for item in value.split(",") if item.strip()]


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()

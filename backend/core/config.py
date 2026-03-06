"""
Configuration and settings.
"""
from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    """Application settings."""

    # Database
    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/layer10"

    # API
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    api_workers: int = 1

    # LLM
    gemini_api_key: Optional[str] = None
    anthropic_api_key: Optional[str] = None
    github_token: Optional[str] = None
    default_model: str = "gemini-2.5-flash"

    # Vector search
    embedding_dimension: int = 768
    similarity_threshold: float = 0.92

    # Extraction
    extraction_timeout: int = 300
    max_retries: int = 3
    confidence_threshold: float = 0.85

    # Redis (for Celery)
    redis_url: str = "redis://localhost:6379/0"

    # Observability
    log_level: str = "INFO"
    trace_enabled: bool = False

    class Config:
        env_file = ".env"
        case_sensitive = False


settings = Settings()

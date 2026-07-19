"""
Patshala AI — Application Configuration

Centralized configuration using pydantic-settings.
All config is loaded from environment variables with sensible defaults.
"""

from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ---- Application ----
    app_name: str = "Patshala AI"
    debug: bool = False
    secret_key: str = "change-me-in-production"

    # ---- CORS ----
    cors_origins: str = "http://localhost:3000"

    # ---- Supabase ----
    supabase_url: str = ""
    supabase_anon_key: str = ""
    supabase_service_role_key: str = ""
    supabase_jwt_secret: str = ""

    # ---- Database ----
    database_url: str = ""

    # ---- Groq AI ----
    groq_api_key: str = ""
    groq_model: str = "llama-3.3-70b-versatile"

    # ---- File Upload ----
    max_upload_size_mb: int = 50
    allowed_file_types: list[str] = ["application/pdf"]

    # ---- Embedding ----
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    embedding_dimension: int = 384
    chunk_size: int = 512
    chunk_overlap: int = 50

    # ---- Paths ----
    faiss_index_dir: str = "data/faiss_indexes"
    upload_dir: str = "data/uploads"

    @property
    def cors_origin_list(self) -> list[str]:
        """Parse comma-separated CORS origins into a list."""
        return [origin.strip() for origin in self.cors_origins.split(",")]


@lru_cache
def get_settings() -> Settings:
    """Cached settings instance — created once per process."""
    return Settings()

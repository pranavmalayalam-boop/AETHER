from functools import lru_cache
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "AETHER"
    app_env: str = "development"
    debug: bool = False
    api_host: str = "127.0.0.1"
    api_port: int = 8000
    cors_origins: str = "http://127.0.0.1:5173,http://localhost:5173"

    # Security & Rate Limiting
    require_api_key: bool = False
    api_access_key: str = Field(default="")
    rate_limit_per_minute: int = 300
    max_image_upload_bytes: int = 15 * 1024 * 1024
    max_video_upload_bytes: int = 250 * 1024 * 1024
    max_data_upload_bytes: int = 10 * 1024 * 1024

    # Database: empty defaults to safe local SQLite dev URL in session.py
    database_url: str = Field(default="")

    # Supabase (server-side only; never expose service role key to frontend)
    supabase_url: str = Field(default="")
    supabase_anon_key: str = Field(default="")
    supabase_service_role_key: str = Field(default="")
    supabase_storage_bucket: str = "aether-media"

    # Redis / RQ background job queue
    redis_url: str = "redis://127.0.0.1:6379/0"
    rq_default_queue: str = "aether-jobs"

    # Optional external LLM key for agent enrichment (deterministic fallback when empty)
    openai_api_key: str = Field(default="")

    # NavIC hardware receiver
    navic_serial_port: str = ""
    navic_baud_rate: int = 115200

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()

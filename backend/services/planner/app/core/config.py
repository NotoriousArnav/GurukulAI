from functools import lru_cache
from typing import List, Optional

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "GurukulAI Planner Service"
    app_env: str = "development"
    api_prefix: str = "/api/v1"
    debug: bool = False

    cors_origins: str = "http://localhost:5173"

    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_db: str = "gurukulai"
    postgres_user: str = "mushak"
    postgres_password: str = "mushak_dev_password"
    database_url: str | None = None

    worker_poll_interval_seconds: float = 2.0
    worker_max_attempts: int = 3

    s3_endpoint_url: str = "http://localhost:9000"
    s3_region: str = "us-east-1"
    s3_access_key_id: str = ""
    s3_secret_access_key: str = ""
    s3_bucket_name: str = "gurukulai"
    s3_uploads_prefix: str = "uploads"
    s3_generated_prefix: str = "generated"
    s3_use_ssl: bool = False

    api_service_url: str = "http://localhost:8000"
    api_service_graphql_path: str = "/api/graphql"

    # LLM / agent
    llm_provider: str = "mock"  # mock | google | openai | openai-compatible | sarvam
    llm_model: Optional[str] = None
    llm_api_key: Optional[str] = None
    llm_base_url: Optional[str] = None
    llm_max_tokens: int = 8000
    llm_temperature: float = 0.4
    quiz_sets_per_lesson: int = 3  # 3-5 recommended
    quiz_questions_per_call: int = 10  # generate each 30-question set in small chunks
    max_materials_per_job: int = 25
    max_chars_per_material: int = 100_000
    max_total_material_chars: int = 400_000

    # Lesson illustrations (Wikimedia Commons, mirrored to object storage)
    images_enabled: bool = True
    images_max_per_lesson: int = 4
    images_search_limit: int = 8
    images_thumb_width: int = 1024
    images_min_width: int = 480
    images_timeout_seconds: float = 20.0
    image_max_bytes: int = 8 * 1024 * 1024
    images_user_agent: Optional[str] = None

    # Lesson podcasts (Gemini multi-speaker TTS, on-demand per lesson)
    podcast_enabled: bool = True
    podcast_tts_model: str = "gemini-2.5-flash-preview-tts"
    podcast_voice_a: str = "Puck"
    podcast_voice_b: str = "Kore"
    podcast_script_min_turns: int = 8
    podcast_script_max_turns: int = 24
    podcast_context_max_chars: int = 12_000
    podcast_tts_timeout_seconds: float = 240.0
    podcast_audio_kbps: int = 64

    # Provider keys (used now/later by planner or other service flows)
    groq_api_key: Optional[str] = None
    google_api_key: Optional[str] = None
    sarvam_api_key: Optional[str] = None

    @field_validator("api_prefix")
    @classmethod
    def normalize_prefix(cls, v: str) -> str:
        if not v.startswith("/"):
            v = "/" + v
        return v.rstrip("/")

    @property
    def cors_origins_list(self) -> List[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def sqlalchemy_database_url(self) -> str:
        if self.database_url:
            return self.database_url
        return (
            f"postgresql+asyncpg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()

from functools import lru_cache
from typing import List

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # App
    app_name: str = "GurukulAI API"
    app_env: str = "development"
    api_prefix: str = "/api"
    debug: bool = False

    # CORS
    cors_origins: str = "http://localhost:5173"

    # Auth / JWT
    jwt_secret_key: str = Field(default="change-me-in-dev", min_length=8)
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60

    # Postgres
    # Defaults mirror the local containers and the root .env so a bare
    # `uv run uvicorn ...` also works; real deployments override via env.
    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_db: str = "gurukulai"
    postgres_user: str = "mushak"
    postgres_password: str = "mushak_dev_password"
    database_url: str | None = None

    # MongoDB
    mongo_uri: str = "mongodb://admin:admin@localhost:27017/?authSource=admin"
    mongo_db: str = "gurukulai"

    # Planner service
    planner_service_url: str = "http://localhost:8001"
    planner_service_api_prefix: str = "/api/v1"
    planner_service_timeout_seconds: float = 30.0

    # S3 / RustFS
    s3_endpoint_url: str = "http://localhost:9000"
    s3_region: str = "us-east-1"
    s3_access_key_id: str = "admin"
    s3_secret_access_key: str = "admin"
    s3_bucket_name: str = "gurukulai"
    s3_use_ssl: bool = False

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

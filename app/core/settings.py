from __future__ import annotations

from functools import lru_cache
from typing import List

from pydantic import AnyHttpUrl, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    app_name: str = "Document Extraction Configurator"
    environment: str = "dev"
    database_url: str = "postgresql+asyncpg://postgres:postgres@db:5432/extract"
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    jwt_secret_key: str = "change-me"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60 * 24
    cors_origins: List[AnyHttpUrl] | List[str] = [
        "http://localhost:3000",
        "http://localhost:5173",
        "https://id-preview--67905f7b-fe35-4176-a474-deb4fe725168.lovable.app",
        "https://1be436015c7a.ngrok-free.app",
    ]
    upload_dir: str = "./data/uploads"
    max_upload_mb: int = 25
    max_doc_chars: int = 120_000

    @field_validator("cors_origins", mode="before")
    @classmethod
    def split_origins(cls, value):
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "AI Account Manager API"
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    database_url: str = "postgresql+psycopg://ai_manager:ai_manager@db:5432/ai_manager"
    timezone: str = "Asia/Shanghai"
    cors_origins: str = "http://localhost:5173"
    bootstrap_users: str = ""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()

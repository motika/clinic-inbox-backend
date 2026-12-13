from functools import lru_cache

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    app_name: str = "Clinic Inbox API"
    app_version: str = "1.0.0"
    debug: bool = False

    database_url: str = "sqlite:///./clinic.db"

    # CORS — extend in .env for production
    allowed_origins: list[str] = ["http://localhost:4200", "http://localhost:4201"]

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


@lru_cache
def get_settings() -> Settings:
    return Settings()

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parents[2]


# Configuracion general del sistema.
class Settings(BaseSettings):
    app_name: str = "Run Next Core"
    app_version: str = "0.1.0"
    app_env: str = "development"

    database_url: str
    test_database_url: str

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


# Cargamos la configuracion una sola vez.
@lru_cache
def get_settings() -> Settings:
    return Settings()

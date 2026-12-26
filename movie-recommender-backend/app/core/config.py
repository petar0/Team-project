"""Application settings, read from environment variables or the .env file."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL

EXAMPLE_JWT_KEY = "insecure-example-key-replace-me-0123456789"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    environment: Literal["development", "production"] = "development"

    postgres_user: str
    postgres_password: str
    postgres_db: str
    postgres_host: str = "localhost"
    postgres_port: int = 5432

    jwt_secret_key: str = Field(min_length=32)
    access_token_expire_minutes: int = Field(default=1440, gt=0)

    cors_origins: str = "http://localhost:5173,http://localhost:3000"

    import_dir: Path = Path("data/sample")
    popularity_votes_percentile: float = Field(default=0.75, ge=0, le=1)
    recommender: str = ""

    @model_validator(mode="after")
    def reject_example_key_in_production(self) -> "Settings":
        if self.environment == "production" and self.uses_example_key:
            raise ValueError("JWT_SECRET_KEY must be changed before running in production")
        return self

    @property
    def uses_example_key(self) -> bool:
        return self.jwt_secret_key == EXAMPLE_JWT_KEY

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def database_url(self) -> URL:
        # URL.create escapes special characters in the password.
        return URL.create(
            "postgresql+psycopg",
            username=self.postgres_user,
            password=self.postgres_password,
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()

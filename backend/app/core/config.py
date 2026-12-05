"""Application configuration loaded from environment variables."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings for the ticket booking backend."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    DATABASE_URL: str = (
        "postgresql+psycopg://postgres:postgres@localhost:5432/ticket_booking"
    )
    HOLD_SECONDS: int = 300
    SWEEP_INTERVAL_SECONDS: int = 15
    MAX_ROWS: int = 50
    MAX_SEATS_PER_ROW: int = 50
    MAX_LABEL_LENGTH: int = 10
    PORT: int = 8080


settings = Settings()


"""Application configuration loaded from environment variables."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central settings for api_gateway.

    All values are read from the environment (or a .env file at the project
    root).  Defaults match the credentials defined in .env.example so the
    service starts without extra setup in development.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # ------------------------------------------------------------------ #
    # PostgreSQL                                                           #
    # ------------------------------------------------------------------ #
    database_url: str = (
        "postgresql+asyncpg://leadpulse:leadpulse_secret@localhost:5434/leadpulse"
    )

    # ------------------------------------------------------------------ #
    # MongoDB                                                              #
    # ------------------------------------------------------------------ #
    mongo_url: str = (
        "mongodb://leadpulse:leadpulse_secret@localhost:27017/leadpulse?authSource=admin"
    )
    mongo_db: str = "leadpulse"

    # ------------------------------------------------------------------ #
    # RabbitMQ                                                             #
    # ------------------------------------------------------------------ #
    rabbitmq_url: str = (
        "amqp://leadpulse:leadpulse_secret@localhost:5672/leadpulse"
    )

    # ------------------------------------------------------------------ #
    # Application                                                          #
    # ------------------------------------------------------------------ #
    app_title: str = "LeadPulse AI — API Gateway"
    app_version: str = "0.1.0"
    debug: bool = False


settings = Settings()

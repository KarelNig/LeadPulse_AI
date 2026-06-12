"""Application configuration for ai_worker_competitors, loaded from environment variables."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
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
    # AI / LLM                                                             #
    # ------------------------------------------------------------------ #
    # When True the worker skips the real LLM call and returns a hardcoded
    # fixture — useful for local development and integration tests.
    use_mock_llm: bool = True

    # Google Gemini API key. Required when use_mock_llm is False.
    gemini_api_key: str = ""

    # ------------------------------------------------------------------ #
    # LangSmith tracing                                                    #
    # ------------------------------------------------------------------ #
    langchain_tracing_v2: str = "false"
    langchain_api_key: str = ""
    langchain_project: str = "LeadPulse_AI"


settings = Settings()

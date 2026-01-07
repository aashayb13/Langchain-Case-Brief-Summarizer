"""
Configuration settings for the Case Brief Summarizer system.
Loads from environment variables with sensible defaults.
"""

from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore"
    )

    # LLM API Keys
    anthropic_api_key: str

    # Database Configuration
    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_db: str = "case_brief_db"
    postgres_user: str = "postgres"
    postgres_password: str

    # Vector Store Configuration
    chroma_persist_dir: str = "./data/chroma_db"

    # Model Configuration
    primary_llm_model: str = "claude-sonnet-4-5-20250929"
    fallback_llm_model: str = "claude-3-5-haiku-20241022"
    llm_temperature_factual: float = 0.3
    llm_temperature_creative: float = 0.4

    # Chunking Configuration
    parent_chunk_size: int = 1500
    child_chunk_size: int = 300
    chunk_overlap: int = 100

    # De-identification
    spacy_model: str = "en_core_web_trf"
    pii_confidence_threshold: float = 0.85

    # Readability
    family_brief_max_grade_level: float = 8.0

    # Logging
    log_level: str = "INFO"
    log_file: str = "./logs/case_brief_summarizer.log"

    # Application
    app_name: str = "Case Brief Summarizer"
    app_version: str = "1.0.0"
    data_dir: str = "./data"

    @property
    def postgres_url(self) -> str:
        """Construct PostgreSQL connection URL."""
        return (
            f"postgresql://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )


# Global settings instance
settings = Settings()

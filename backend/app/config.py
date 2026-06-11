from pydantic_settings import BaseSettings, SettingsConfigDict
from functools import lru_cache


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env")

    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/senai_crm"
    redis_url: str = "redis://localhost:6379/0"
    llm_api_key: str = ""
    llm_model: str = "anthropic/claude-sonnet-4-20250514"
    embedding_model: str = "all-MiniLM-L6-v2"
    max_thread_emails: int = 50
    max_chunk_size: int = 400
    chunk_overlap: int = 50
    top_k_rag: int = 3
    sentiment_threshold: float = -0.6
    scrape_cache_ttl: int = 21600
    confidence_threshold: float = 0.70
    max_agent_steps: int = 6
    log_level: str = "INFO"
    environment: str = "development"


@lru_cache()
def get_settings() -> Settings:
    return Settings()

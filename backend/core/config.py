from typing import Optional
from pydantic_settings import BaseSettings
from pathlib import Path


# Determine the .env file location relative to this file
_ENV_FILE = Path(__file__).resolve().parent.parent / ".env"


class Settings(BaseSettings):
    PROJECT_NAME: str = "SF-Agentic-Delivery-OS"
    API_V1_STR: str = "/api"

    # Database Configuration
    DATABASE_URL: str = ""

    # Summarization Configuration
    CONVERSATION_SUMMARY_TRIGGER: int = 20
    CONVERSATION_SUMMARY_WINDOW: int = 10

    # LLM Configuration
    LLM_PROVIDER: str = "claude"
    LLM_MODEL: Optional[str] = None

    # API Keys (loaded from .env)
    gemini_api_key: str = ""
    anthropic_api_key: str = ""
    openai_api_key: str = ""

    class Config:
        case_sensitive = False
        env_file = str(_ENV_FILE)
        env_file_encoding = "utf-8"
        extra = "ignore"  # Ignore extra env vars

settings = Settings()

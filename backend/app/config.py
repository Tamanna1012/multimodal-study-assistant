"""All settings live here. Secrets come from backend/.env."""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_FILE = Path(__file__).resolve().parent.parent / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore")

    gemini_api_key: str = ""
    database_url: str = ""
    gemini_model: str = "gemini-3.8-flash"
    gemini_backup_model: str = "gemini-3.5-flash-lite"
    frontend_url: str = "http://localhost:5173"

    # These limits protect the free Gemini quota and the small free server.
    max_pdf_mb: int = 10
    max_pdf_pages: int = 50
    max_text_chars: int = 300_000


settings = Settings()

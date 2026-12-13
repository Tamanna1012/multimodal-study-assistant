"""All settings live here. Secrets come from backend/.env."""

from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_FILE = Path(__file__).resolve().parent.parent / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore")

    gemini_api_key: str = ""
    database_url: str = ""
    # Signs the login tokens. Anyone who knows it can log in as any user.
    jwt_secret: str = Field(min_length=32)
    login_hours: int = 24
    # The larger gemini-3.8-flash allows only 20 free requests a day and was much
    # slower in our tests, so it is the backup.
    gemini_model: str = "gemini-3.5-flash-lite"
    gemini_backup_model: str = "gemini-3.8-flash"
    gemini_audio_model: str = "gemini-transcribe-1"
    gemini_embedding_model: str = "gemini-embedding-2"
    frontend_url: str = "http://localhost:5173"

    # A summary, question, quiz, photo set or recording counts as one request.
    daily_requests_per_user: int = 40
    daily_requests_total: int = 200

    # These limits protect the free Gemini quota and the small free server.
    max_pdf_mb: int = 10
    max_pdf_pages: int = 50
    max_photos: int = 5
    max_photo_mb: int = 10
    max_audio_mb: int = 20
    max_text_chars: int = 300_000

    # How many chunks to give Gemini, and how similar a chunk must be to count.
    # The similarity limit is low on purpose, so it only removes clearly unrelated text
    # and Gemini decides the rest. The test questions will show if it should be higher.
    search_results: int = 6
    min_similarity: float = 0.1

    quiz_questions: int = 5
    quiz_chunks: int = 12
    # A topic is weak below this percent, once it has enough answers to judge.
    weak_topic_percent: int = 60
    weak_topic_min_answers: int = 3


settings = Settings()

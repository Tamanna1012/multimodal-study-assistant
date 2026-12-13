"""Share the one free Gemini quota fairly between users."""

from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.errors import AppError
from app.models import AiRequest


def use_ai_request(db: Session, user_id: int) -> None:
    """Count one request, or stop if today's limit is reached. A day starts at midnight UTC."""
    midnight = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    today = select(func.count()).select_from(AiRequest).where(AiRequest.created_at >= midnight)

    if db.scalar(today.where(AiRequest.user_id == user_id)) >= settings.daily_requests_per_user:
        raise AppError(429, "You reached your daily limit. Please come back tomorrow.")
    if db.scalar(today) >= settings.daily_requests_total:
        raise AppError(429, "This free app reached its daily limit. Please come back tomorrow.")
    db.add(AiRequest(user_id=user_id))
    db.commit()

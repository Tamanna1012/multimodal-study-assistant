"""The only file that talks to Gemini."""

import logging
from functools import lru_cache

from google import genai
from google.genai import types

from app.config import settings
from app.errors import AppError

logger = logging.getLogger(__name__)


@lru_cache
def get_client() -> genai.Client:
    if not settings.gemini_api_key:
        raise AppError(500, "The server has no Gemini API key. Add GEMINI_API_KEY to backend/.env.")
    return genai.Client(
        api_key=settings.gemini_api_key,
        http_options=types.HttpOptions(
            timeout=90_000,  # milliseconds
            retry_options=types.HttpRetryOptions(attempts=2),
        ),
    )


def generate_text(system_instruction: str, prompt: str) -> str:
    """Ask the main model. If it is busy or out of quota, ask the backup model."""
    client = get_client()
    status = None

    for model in (settings.gemini_model, settings.gemini_backup_model):
        try:
            interaction = client.interactions.create(
                model=model,
                system_instruction=system_instruction,
                input=prompt,
                store=False,  # Ask Google not to keep this conversation.
            )
        except Exception as error:
            # API errors carry a status code. Network errors have none.
            status = getattr(error, "status_code", None)
            logger.warning("Gemini model %s failed: status=%s %r", model, status, error)
            if status is not None and status != 429 and status < 500:
                raise AppError(
                    502, "Gemini refused the request. Check the API key and model name."
                ) from error
            continue

        text = (interaction.output_text or "").strip()
        if interaction.status == "completed" and text:
            return text
        logger.warning("Gemini model %s gave no full answer: %s", model, interaction.status)
        status = None

    if status == 429:
        raise AppError(429, "The free Gemini limit is reached. Wait a minute, or try tomorrow.")
    raise AppError(503, "Gemini is not responding right now. Please try again soon.")

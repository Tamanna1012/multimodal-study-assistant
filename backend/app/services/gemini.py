"""The only file that talks to Gemini."""

import logging
from functools import lru_cache

from google import genai
from google.genai import types

from app.config import settings
from app.errors import AppError
from app.models import EMBEDDING_SIZE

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


def get_status(error: Exception) -> int | None:
    """Read the HTTP status. The two Gemini APIs name it differently. Network errors have none."""
    return getattr(error, "status_code", None) or getattr(error, "code", None)


def is_our_fault(status: int | None) -> bool:
    """A bad key or model name will fail again, so there is no point in retrying."""
    return status is not None and status != 429 and status < 500


def explain(status: int | None) -> AppError:
    if status == 429:
        return AppError(429, "The free Gemini limit is reached. Wait a minute, or try tomorrow.")
    if is_our_fault(status):
        return AppError(502, "Gemini refused the request. Check the API key and model name.")
    return AppError(503, "Gemini is not responding right now. Please try again soon.")


def generate_text(system_instruction: str, prompt: str, schema: dict | None = None) -> str:
    """Ask the main model. If it is busy or out of quota, ask the backup model.

    Give a JSON schema to get JSON back instead of plain text.
    """
    client = get_client()
    request = {
        "system_instruction": system_instruction,
        "input": prompt,
        "store": False,  # Ask Google not to keep this conversation.
    }
    if schema:
        request["response_format"] = {
            "type": "text",
            "mime_type": "application/json",
            "schema": schema,
        }

    status = None
    for model in (settings.gemini_model, settings.gemini_backup_model):
        try:
            interaction = client.interactions.create(model=model, **request)
        except Exception as error:
            status = get_status(error)
            logger.warning("Gemini model %s failed: status=%s %r", model, status, error)
            if is_our_fault(status):
                raise explain(status) from error
            continue

        text = (interaction.output_text or "").strip()
        if interaction.status == "completed" and text:
            return text
        logger.warning("Gemini model %s gave no full answer: %s", model, interaction.status)
        status = None

    raise explain(status)


def embed_texts(texts: list[str]) -> list[list[float]]:
    """Turn each text into a vector. Similar meanings give similar vectors.

    There is no backup model here, because vectors from two models cannot be compared.
    """
    try:
        response = get_client().models.embed_content(
            model=settings.gemini_embedding_model,
            # Plain strings would be merged into one vector, so wrap each one.
            contents=[types.Content(parts=[types.Part(text=text)]) for text in texts],
            config=types.EmbedContentConfig(output_dimensionality=EMBEDDING_SIZE),
        )
    except AppError:
        raise
    except Exception as error:
        logger.warning("Gemini embedding failed: %r", error)
        raise explain(get_status(error)) from error

    vectors = [embedding.values for embedding in response.embeddings or []]
    if len(vectors) != len(texts):
        logger.warning("Asked for %s vectors, got %s", len(texts), len(vectors))
        raise explain(None)
    return vectors

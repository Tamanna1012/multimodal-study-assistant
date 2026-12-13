"""The only file that talks to Gemini."""

import io
import logging
import time
from dataclasses import dataclass
from functools import lru_cache

from google import genai
from google.genai import types

from app.config import settings
from app.errors import AppError
from app.models import EMBEDDING_SIZE

logger = logging.getLogger(__name__)


@lru_cache
def get_client(for_audio: bool = False) -> genai.Client:
    if not settings.gemini_api_key:
        raise AppError(500, "The server has no Gemini API key. Add GEMINI_API_KEY to backend/.env.")
    return genai.Client(
        api_key=settings.gemini_api_key,
        http_options=types.HttpOptions(
            # Long recordings need more time. The transcription docs use v1beta.
            timeout=300_000 if for_audio else 90_000,  # milliseconds
            api_version="v1beta" if for_audio else "v1",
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


def generate_text(
    system_instruction: str, prompt: str | list[dict], schema: dict | None = None
) -> str:
    """Ask the main model. If it is busy or out of quota, ask the backup model.

    The prompt is text, or a list of text and image parts.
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


@dataclass
class Word:
    start: float  # seconds from the beginning of the recording
    text: str


def transcribe_audio(data: bytes, mime_type: str) -> list[Word]:
    """Turn speech into words with their times. The uploaded copy is always deleted."""
    client = get_client(for_audio=True)
    uploaded = None
    try:
        uploaded = client.files.upload(
            file=io.BytesIO(data), config=types.UploadFileConfig(mime_type=mime_type)
        )
        uploaded = wait_until_ready(client, uploaded)
        interaction = client.interactions.create(
            model=settings.gemini_audio_model,
            input=[{"type": "audio", "uri": uploaded.uri, "mime_type": mime_type}],
            generation_config={
                "transcription_config": {
                    "mode": {"type": "verbatim", "timestamp_granularities": ["word"]}
                }
            },
            store=False,
        )
    except AppError:
        raise
    except Exception as error:
        status = get_status(error)
        logger.warning("Gemini transcription failed: status=%s %r", status, error)
        if uploaded and status == 400:  # The key worked for the upload, so blame the file.
            raise AppError(
                422, "Gemini could not process this recording. It may be damaged or not be audio."
            ) from error
        raise explain(status) from error
    finally:
        if uploaded:
            delete_file(client, uploaded.name)

    if interaction.status != "completed":
        logger.warning("Transcription stopped early: %s", interaction.status)
        raise AppError(502, "The recording was only partly read. Please try a shorter one.")
    return [
        Word(float(note.start_offset.rstrip("s")), note.text)
        for step in interaction.steps or []
        for content in getattr(step, "content", None) or []
        for note in getattr(content, "annotations", None) or []
        if note.type == "word_info" and note.start_offset and note.text
    ]


def wait_until_ready(client: genai.Client, file: types.File) -> types.File:
    for _ in range(30):
        if file.state != types.FileState.PROCESSING:
            break
        time.sleep(1)
        file = client.files.get(name=file.name)
    if file.state in (types.FileState.PROCESSING, types.FileState.FAILED):
        raise AppError(503, "Gemini could not prepare this recording. Please try again.")
    return file


def delete_file(client: genai.Client, name: str) -> None:
    try:
        client.files.delete(name=name)
    except Exception as error:  # Google removes it after 48 hours anyway.
        logger.warning("Could not delete the uploaded recording: %r", error)

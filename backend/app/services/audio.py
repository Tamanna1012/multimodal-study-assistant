"""Turn lecture audio into text, split into parts that start at a known minute."""

from app.config import settings
from app.errors import AppError
from app.services.gemini import Word, transcribe_audio
from app.services.pdf import clean_text

MAX_PART_SECONDS = 120  # Start a new part by now, even in the middle of a sentence.


def find_audio_type(data: bytes) -> str:
    """Look at the first bytes, because a file name can be wrong."""
    if data.startswith(b"RIFF") and data[8:12] == b"WAVE":
        return "audio/wav"
    if data.startswith(b"fLaC"):
        return "audio/flac"
    if data.startswith(b"OggS"):
        return "audio/ogg"
    if data.startswith(b"\x1a\x45\xdf\xa3"):
        return "audio/webm"
    if data[4:8] == b"ftyp":
        return "audio/m4a"
    if data[:2] in (b"\xff\xf1", b"\xff\xf9"):
        return "audio/aac"
    if data.startswith(b"ID3") or (data[:1] == b"\xff" and data[1:2] >= b"\xe0"):
        return "audio/mp3"
    raise AppError(415, "This is not a supported audio file. Please use MP3, M4A, WAV or OGG.")


def group_by_minute(words: list[Word]) -> dict[int, str]:
    """Join words into parts of at least a minute that end with a full sentence.

    The key is the minute in which the part starts. Minute 1 is the first minute.
    """
    parts: dict[int, list[str]] = {}
    minute = 0
    part_start = 0.0
    sentence_ended = True
    for word in words:
        next_minute = int(word.start // 60) + 1
        too_long = word.start - part_start >= MAX_PART_SECONDS
        if minute == 0 or (next_minute > minute and (sentence_ended or too_long)):
            minute = next_minute
            part_start = word.start
        parts.setdefault(minute, []).append(word.text)
        sentence_ended = word.text.endswith((".", "?", "!", "।"))
    return {minute: clean_text(" ".join(texts)) for minute, texts in parts.items()}


def read_audio(data: bytes) -> dict[int, str]:
    if len(data) > settings.max_audio_mb * 1024 * 1024:
        raise AppError(
            413,
            f"This recording is too big. The limit is {settings.max_audio_mb} MB. "
            "Try saving it as a smaller MP3, or split it.",
        )
    parts = group_by_minute(transcribe_audio(data, find_audio_type(data)))
    if not any(parts.values()):
        raise AppError(422, "No speech was found in this recording.")
    if sum(len(text) for text in parts.values()) > settings.max_text_chars:
        raise AppError(413, "This recording is too long. Please split it into smaller files.")
    return parts

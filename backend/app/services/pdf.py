"""Check a PDF and read its text page by page."""

import io
import logging

from pypdf import PdfReader

from app.config import settings
from app.errors import AppError

logger = logging.getLogger(__name__)


def clean_text(text: str) -> str:
    """Remove characters that a Postgres text column cannot store."""
    return text.replace("\x00", "").encode("utf-8", "ignore").decode("utf-8").strip()


def extract_pages(data: bytes) -> list[str]:
    """Return one string per page. An empty string means no text was found."""
    if len(data) > settings.max_pdf_mb * 1024 * 1024:
        raise AppError(413, f"This file is too big. The limit is {settings.max_pdf_mb} MB.")

    # Check the content, because anyone can rename a file to end in .pdf.
    if b"%PDF-" not in data[:1024]:
        raise AppError(415, "This is not a PDF file. Please upload a PDF.")

    try:
        reader = PdfReader(io.BytesIO(data))
        # Some PDFs are encrypted with an empty password and open normally.
        if reader.is_encrypted and not reader.decrypt(""):
            raise AppError(422, "This PDF has a password. Please remove it and try again.")

        page_count = len(reader.pages)
        if page_count > settings.max_pdf_pages:
            raise AppError(
                413,
                f"This PDF has {page_count} pages. The limit is {settings.max_pdf_pages}.",
            )
        pages = [clean_text(page.extract_text() or "") for page in reader.pages]
    except AppError:
        raise
    except Exception as error:  # Broken PDFs can fail in many different ways.
        logger.warning("Could not read PDF: %r", error)
        raise AppError(422, "This PDF could not be read. It may be damaged.") from error

    if not any(pages):
        raise AppError(
            422, "No text was found. This PDF looks scanned, so there is nothing to read yet."
        )
    if sum(len(text) for text in pages) > settings.max_text_chars:
        raise AppError(413, "This PDF has too much text. Please split it into smaller files.")
    return pages

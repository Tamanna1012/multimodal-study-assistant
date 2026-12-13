"""Upload, list, read, summarise and delete documents.

PDFs, photos and audio all end up as numbered pieces of text, so summaries and
questions work the same way for all three.
"""

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, UploadFile
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import get_current_user_id
from app.config import settings
from app.db import get_db
from app.errors import AppError
from app.limits import use_ai_request
from app.models import Chunk, Document, Page
from app.services.audio import read_audio
from app.services.chunking import split_text
from app.services.pdf import clean_text, extract_pages
from app.services.photos import read_photos
from app.services.summary import summarise

router = APIRouter(prefix="/documents", tags=["documents"])

Db = Annotated[Session, Depends(get_db)]
UserId = Annotated[int, Depends(get_current_user_id)]


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    kind: str
    filename: str
    page_count: int
    pages_without_text: int
    summary: str | None
    created_at: datetime


class PageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    page_number: int
    text: str


def get_own_document(document_id: int, db: Db, user_id: UserId) -> Document:
    """Find a document, but only if it belongs to this user."""
    document = db.scalar(
        select(Document).where(Document.id == document_id, Document.user_id == user_id)
    )
    if document is None:
        raise AppError(404, "Document not found.")
    return document


OwnDocument = Annotated[Document, Depends(get_own_document)]


def read_upload(file: UploadFile, limit_mb: int) -> bytes:
    """Read one byte past the limit: enough to know the file is too big."""
    return file.file.read(limit_mb * 1024 * 1024 + 1)


def save_document(
    db: Session, user_id: int, kind: str, filename: str | None, pages: dict[int, str]
) -> Document:
    """Save the text. The key of pages is the page, photo or minute number."""
    document = Document(
        user_id=user_id,
        kind=kind,
        filename=clean_text(filename or "")[:255] or "notes",
        page_count=max(pages),
        pages_without_text=sum(not text for text in pages.values()),
        pages=[Page(page_number=number, text=text) for number, text in pages.items()],
        chunks=[
            Chunk(page_number=number, text=chunk)
            for number, text in pages.items()
            for chunk in split_text(text)
        ],
    )
    db.add(document)
    db.commit()
    return document


@router.post("", status_code=201, response_model=DocumentOut)
def upload_pdf(file: UploadFile, db: Db, user_id: UserId):
    pages = extract_pages(read_upload(file, settings.max_pdf_mb))
    return save_document(db, user_id, "pdf", file.filename, dict(enumerate(pages, 1)))


@router.post("/photos", status_code=201, response_model=DocumentOut)
def upload_photos(files: list[UploadFile], db: Db, user_id: UserId):
    if len(files) > settings.max_photos:
        raise AppError(413, f"Please choose up to {settings.max_photos} photos at a time.")
    use_ai_request(db, user_id)
    texts = read_photos([read_upload(file, settings.max_photo_mb) for file in files])
    return save_document(db, user_id, "photo", files[0].filename, dict(enumerate(texts, 1)))


@router.post("/audio", status_code=201, response_model=DocumentOut)
def upload_audio(file: UploadFile, db: Db, user_id: UserId):
    use_ai_request(db, user_id)
    parts = read_audio(read_upload(file, settings.max_audio_mb))
    return save_document(db, user_id, "audio", file.filename, parts)


@router.get("", response_model=list[DocumentOut])
def list_documents(db: Db, user_id: UserId):
    return db.scalars(
        select(Document).where(Document.user_id == user_id).order_by(Document.id.desc())
    ).all()


@router.get("/{document_id}/pages", response_model=list[PageOut])
def list_pages(document: OwnDocument):
    return document.pages


@router.post("/{document_id}/summary", response_model=DocumentOut)
def create_summary(document: OwnDocument, db: Db, user_id: UserId):
    # A saved summary is reused, so opening it again costs no Gemini quota.
    if document.summary is None:
        use_ai_request(db, user_id)
        document.summary = summarise([page.text for page in document.pages])
        db.commit()
    return document


@router.delete("/{document_id}", status_code=204)
def delete_document(document: OwnDocument, db: Db):
    db.delete(document)
    db.commit()

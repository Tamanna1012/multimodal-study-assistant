"""Upload, list, read, summarise and delete documents."""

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
from app.models import Chunk, Document, Page
from app.services.chunking import split_text
from app.services.pdf import clean_text, extract_pages
from app.services.summary import summarise

router = APIRouter(prefix="/documents", tags=["documents"])

Db = Annotated[Session, Depends(get_db)]
UserId = Annotated[int, Depends(get_current_user_id)]


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    filename: str
    page_count: int
    pages_without_text: int
    summary: str | None
    created_at: datetime


def get_own_document(document_id: int, db: Db, user_id: UserId) -> Document:
    """Find a document, but only if it belongs to this user."""
    document = db.scalar(
        select(Document).where(Document.id == document_id, Document.user_id == user_id)
    )
    if document is None:
        raise AppError(404, "Document not found.")
    return document


OwnDocument = Annotated[Document, Depends(get_own_document)]


@router.post("", status_code=201, response_model=DocumentOut)
def upload_document(file: UploadFile, db: Db, user_id: UserId):
    # Read one byte past the limit: enough to know the file is too big.
    data = file.file.read(settings.max_pdf_mb * 1024 * 1024 + 1)
    pages = extract_pages(data)

    document = Document(
        user_id=user_id,
        filename=clean_text(file.filename or "")[:255] or "notes.pdf",
        page_count=len(pages),
        pages_without_text=pages.count(""),
        pages=[Page(page_number=number, text=text) for number, text in enumerate(pages, 1)],
        chunks=[
            Chunk(page_number=number, text=chunk)
            for number, text in enumerate(pages, 1)
            for chunk in split_text(text)
        ],
    )
    db.add(document)
    db.commit()
    return document


@router.get("", response_model=list[DocumentOut])
def list_documents(db: Db, user_id: UserId):
    return db.scalars(
        select(Document).where(Document.user_id == user_id).order_by(Document.id.desc())
    ).all()


@router.post("/{document_id}/summary", response_model=DocumentOut)
def create_summary(document: OwnDocument, db: Db):
    # A saved summary is reused, so opening it again costs no Gemini quota.
    if document.summary is None:
        document.summary = summarise([page.text for page in document.pages])
        db.commit()
    return document


@router.delete("/{document_id}", status_code=204)
def delete_document(document: OwnDocument, db: Db):
    db.delete(document)
    db.commit()

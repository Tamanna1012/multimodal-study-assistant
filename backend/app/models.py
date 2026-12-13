"""Database tables."""

from datetime import datetime, timezone

from pgvector.sqlalchemy import VECTOR
from sqlalchemy import JSON, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base

EMBEDDING_SIZE = 768


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    kind: Mapped[str] = mapped_column(String(10))  # pdf, photo or audio
    filename: Mapped[str] = mapped_column(String(255))
    page_count: Mapped[int]
    pages_without_text: Mapped[int] = mapped_column(default=0)
    summary: Mapped[str | None] = mapped_column(Text, default=None)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )

    pages: Mapped[list["Page"]] = relationship(
        cascade="all, delete-orphan", order_by="Page.page_number"
    )
    chunks: Mapped[list["Chunk"]] = relationship(cascade="all, delete-orphan")
    quizzes: Mapped[list["Quiz"]] = relationship(cascade="all, delete-orphan")


class Page(Base):
    """The text of one PDF page, one photo, or one part of a recording.

    For audio, page_number is the minute in which the part starts.
    """

    __tablename__ = "pages"

    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id"), index=True)
    page_number: Mapped[int]
    text: Mapped[str] = mapped_column(Text)


class Chunk(Base):
    """A small piece of one page, with a vector that stands for its meaning."""

    __tablename__ = "chunks"

    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id"), index=True)
    page_number: Mapped[int]
    text: Mapped[str] = mapped_column(Text)
    # Empty until the first question. SQLite has no vector type, so it uses JSON.
    embedding: Mapped[list[float] | None] = mapped_column(
        VECTOR(EMBEDDING_SIZE).with_variant(JSON(none_as_null=True), "sqlite"), default=None
    )


class Quiz(Base):
    __tablename__ = "quizzes"

    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id"), index=True)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)

    questions: Mapped[list["QuizQuestion"]] = relationship(
        cascade="all, delete-orphan", order_by="QuizQuestion.id"
    )


class QuizQuestion(Base):
    __tablename__ = "quiz_questions"

    id: Mapped[int] = mapped_column(primary_key=True)
    quiz_id: Mapped[int] = mapped_column(ForeignKey("quizzes.id"), index=True)
    topic: Mapped[str] = mapped_column(String(80))
    question: Mapped[str] = mapped_column(Text)
    options: Mapped[list[str]] = mapped_column(JSON)
    correct_option: Mapped[int]
    explanation: Mapped[str] = mapped_column(Text)
    page_number: Mapped[int]
    chosen_option: Mapped[int | None] = mapped_column(default=None)  # Empty until answered.


class AiRequest(Base):
    """One row for each use of Gemini, so we can apply daily limits."""

    __tablename__ = "ai_requests"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), index=True
    )

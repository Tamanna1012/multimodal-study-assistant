"""Find the chunks that are closest in meaning to a question."""

import logging
import math
from dataclasses import dataclass

from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from app.config import settings
from app.models import Chunk, Document
from app.services.gemini import embed_texts

logger = logging.getLogger(__name__)

BATCH_SIZE = 50


@dataclass
class Match:
    document_id: int
    kind: str
    filename: str
    page_number: int
    text: str
    similarity: float


def own_chunks(query: Select, user_id: int, document_id: int | None) -> Select:
    """Limit a query to this user's chunks, and to one document if asked."""
    query = query.join(Document, Chunk.document_id == Document.id).where(
        Document.user_id == user_id
    )
    return query if document_id is None else query.where(Document.id == document_id)


def embed_missing_chunks(db: Session, user_id: int, document_id: int | None) -> None:
    """Give a vector to every chunk that has none yet.

    Each batch is saved at once, so after an API limit we continue from there.
    """
    missing = db.execute(
        own_chunks(select(Chunk, Document.filename), user_id, document_id)
        .where(Chunk.embedding.is_(None))
        .order_by(Chunk.id)
    ).all()
    for start in range(0, len(missing), BATCH_SIZE):
        batch = missing[start : start + BATCH_SIZE]
        # The embedding model expects this exact format for stored text.
        vectors = embed_texts([f"title: {name} | text: {chunk.text}" for chunk, name in batch])
        for (chunk, _), vector in zip(batch, vectors, strict=True):
            chunk.embedding = vector
        db.commit()


def search(db: Session, user_id: int, question: str, document_id: int | None) -> list[Match]:
    embed_missing_chunks(db, user_id, document_id)
    vector = embed_texts([f"task: question answering | query: {question}"])[0]

    columns = (Document.id, Document.kind, Document.filename, Chunk.page_number, Chunk.text)
    if db.get_bind().dialect.name == "postgresql":
        distance = Chunk.embedding.cosine_distance(vector)
        query = own_chunks(select(*columns, 1 - distance), user_id, document_id)
        rows = db.execute(query.order_by(distance).limit(settings.search_results)).all()
    else:
        # SQLite has no vector search, so compare in Python. Local use and tests only.
        query = own_chunks(select(*columns, Chunk.embedding), user_id, document_id)
        rows = [(*row[:5], cosine_similarity(vector, row[5])) for row in db.execute(query)]
        rows = sorted(rows, key=lambda row: row[5], reverse=True)[: settings.search_results]

    matches = [Match(*row) for row in rows]
    logger.info("Similarity scores: %s", [round(match.similarity, 3) for match in matches])
    return [match for match in matches if match.similarity >= settings.min_similarity]


def cosine_similarity(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    return dot / ((math.hypot(*a) * math.hypot(*b)) or 1)

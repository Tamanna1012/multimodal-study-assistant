"""Ask a question about one document or about all notes."""

from typing import Annotated

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, StringConstraints

from app.limits import use_ai_request
from app.routes.documents import Db, UserId, get_own_document
from app.services.answer import answer_question
from app.services.retrieval import search

router = APIRouter(prefix="/questions", tags=["questions"])


class QuestionIn(BaseModel):
    question: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)
    ]
    document_id: int | None = None  # None means search all of the user's notes.


class SourceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    document_id: int
    kind: str
    filename: str
    page_number: int
    text: str


class AnswerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    text: str
    found: bool
    sources: list[SourceOut]


@router.post("", response_model=AnswerOut)
def ask(body: QuestionIn, db: Db, user_id: UserId):
    if body.document_id is not None:
        get_own_document(body.document_id, db, user_id)  # Gives a 404 if it is not theirs.
    use_ai_request(db, user_id)
    matches = search(db, user_id, body.question, body.document_id)
    return answer_question(body.question, matches)

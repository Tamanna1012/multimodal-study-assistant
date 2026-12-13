"""Create quizzes, mark answers and show weak topics."""

from datetime import datetime, timezone

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict
from sqlalchemy import Integer, cast, func, select

from app.config import settings
from app.errors import AppError
from app.limits import use_ai_request
from app.models import Document, Quiz, QuizQuestion
from app.routes.documents import Db, UserId, get_own_document
from app.services.quiz import write_quiz

router = APIRouter(tags=["quizzes"])


class QuizIn(BaseModel):
    document_id: int


class QuestionOut(BaseModel):
    """Has no correct answer, so nobody can find it in the browser before answering."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    topic: str
    question: str
    options: list[str]


class QuizOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    questions: list[QuestionOut]


class AnswersIn(BaseModel):
    answers: dict[int, int]  # question id to the number of the chosen option


class MarkedQuestionOut(QuestionOut):
    chosen_option: int
    correct_option: int
    explanation: str
    page_number: int


class ResultOut(BaseModel):
    score: int
    questions: list[MarkedQuestionOut]


class TopicOut(BaseModel):
    document_id: int
    filename: str
    topic: str
    answered: int
    correct: int
    percent: int
    status: str  # "weak", "good" or "new"


@router.post("/quizzes", status_code=201, response_model=QuizOut)
def create_quiz(body: QuizIn, db: Db, user_id: UserId):
    document = get_own_document(body.document_id, db, user_id)
    use_ai_request(db, user_id)
    known_topics = db.scalars(
        select(QuizQuestion.topic)
        .join(Quiz)
        .where(Quiz.document_id == document.id)
        .distinct()
        .order_by(QuizQuestion.topic)
    ).all()
    quiz = Quiz(document_id=document.id, questions=write_quiz(document.chunks, list(known_topics)))
    db.add(quiz)
    db.commit()
    return quiz


@router.post("/quizzes/{quiz_id}/answers", response_model=ResultOut)
def mark_quiz(quiz_id: int, body: AnswersIn, db: Db, user_id: UserId):
    quiz = db.scalar(
        select(Quiz)
        .join(Document)
        .where(Quiz.id == quiz_id, Document.user_id == user_id)
        .with_for_update(of=Quiz)  # Two clicks at once must not count twice.
    )
    if quiz is None:
        raise AppError(404, "Quiz not found.")
    if quiz.submitted_at is not None:
        raise AppError(409, "You already answered this quiz. Please start a new one.")
    if set(body.answers) != {question.id for question in quiz.questions}:
        raise AppError(422, "Please answer every question.")

    for question in quiz.questions:
        chosen = body.answers[question.id]
        if not 0 <= chosen < len(question.options):
            raise AppError(422, "One of the answers is not an option.")
        question.chosen_option = chosen
    quiz.submitted_at = datetime.now(timezone.utc)
    db.commit()
    score = sum(question.chosen_option == question.correct_option for question in quiz.questions)
    return {"score": score, "questions": quiz.questions}


@router.get("/topics", response_model=list[TopicOut])
def list_topics(db: Db, user_id: UserId):
    """Results for each topic, weakest first. Only answered quizzes count."""
    answered = func.count()
    correct = func.sum(cast(QuizQuestion.chosen_option == QuizQuestion.correct_option, Integer))
    rows = db.execute(
        select(Document.id, Document.filename, QuizQuestion.topic, answered, correct)
        .join(Quiz, Quiz.document_id == Document.id)
        .join(QuizQuestion, QuizQuestion.quiz_id == Quiz.id)
        .where(Document.user_id == user_id, QuizQuestion.chosen_option.is_not(None))
        .group_by(Document.id, Document.filename, QuizQuestion.topic)
    ).all()

    topics = []
    for document_id, filename, topic, total, right in rows:
        percent = round(100 * right / total)
        if total < settings.weak_topic_min_answers:
            status = "new"  # Too few answers to judge fairly.
        else:
            status = "weak" if percent < settings.weak_topic_percent else "good"
        topics.append(
            TopicOut(
                document_id=document_id,
                filename=filename,
                topic=topic,
                answered=total,
                correct=right,
                percent=percent,
                status=status,
            )
        )
    order = {"weak": 0, "new": 1, "good": 2}
    return sorted(topics, key=lambda item: (order[item.status], item.percent, item.topic))

"""Quizzes. Gemini is faked, so these tests do not measure how good the questions are."""

import json

import pytest

from app import db
from app.config import settings
from app.models import Quiz, QuizQuestion
from app.services import quiz
from tests.conftest import sign_up
from tests.test_documents import upload


def draft(topic="Deadlock", **changes):
    question = {
        "topic": topic,
        "question": "How many conditions?",
        "correct_answer": "Four",
        "wrong_answers": ["One", "Two", "Three"],
        "explanation": "The notes list four.",
        "source": 1,
    }
    return question | changes


@pytest.fixture
def gemini(monkeypatch):
    """Call gemini(draft, ...) to choose the quiz. Returns the prompts it was sent."""
    prompts = []

    def _set(*drafts):
        def generate(system_instruction, prompt, schema=None):
            prompts.append(prompt)
            return json.dumps({"questions": drafts})

        monkeypatch.setattr(quiz, "generate_text", generate)
        return prompts

    return _set


@pytest.fixture
def document_id(client, make_pdf):
    return upload(client, make_pdf(["Deadlock needs four conditions"])).json()["id"]


def start(client, document_id):
    return client.post("/quizzes", json={"document_id": document_id})


def answer(client, quiz_body, right):
    """Answer a quiz. The list right says which questions to get right."""
    answers = {}
    for question, is_right in zip(quiz_body["questions"], right, strict=True):
        wanted = "Four" if is_right else "One"
        answers[question["id"]] = question["options"].index(wanted)
    return client.post(f"/quizzes/{quiz_body['id']}/answers", json={"answers": answers})


def test_quiz_hides_answers_until_marked(client, document_id, gemini):
    gemini(draft(), draft())
    body = start(client, document_id).json()
    assert set(body["questions"][0]) == {"id", "topic", "question", "options"}

    result = answer(client, body, [True, False]).json()
    assert result["score"] == 1
    marked = result["questions"][0]
    assert marked["options"][marked["correct_option"]] == "Four"
    assert (marked["page_number"], marked["explanation"]) == (1, "The notes list four.")


def test_quiz_can_be_answered_once(client, document_id, gemini):
    gemini(draft())
    body = start(client, document_id).json()
    assert answer(client, body, [False]).status_code == 200
    assert answer(client, body, [True]).status_code == 409
    assert client.get("/topics").json()[0]["correct"] == 0


def test_incomplete_or_impossible_answers(client, document_id, gemini):
    gemini(draft())
    body = start(client, document_id).json()
    url, question_id = f"/quizzes/{body['id']}/answers", body["questions"][0]["id"]
    for answers in ({}, {question_id: 4}, {question_id: -1}, {999: 0}):
        assert client.post(url, json={"answers": answers}).status_code == 422
    assert client.get("/topics").json() == []
    assert answer(client, body, [True]).status_code == 200


@pytest.mark.parametrize(
    "bad",
    [
        {"source": 99},
        {"source": 0},
        {"wrong_answers": ["One", "Two"]},
        {"wrong_answers": ["four", "Two", "Three"]},
        {"wrong_answers": ["", "Two", "Three"]},
        {"topic": " "},
        {"question": ""},
    ],
)
def test_bad_questions_are_dropped(client, document_id, gemini, bad):
    gemini(draft(**bad), draft())
    assert len(start(client, document_id).json()["questions"]) == 1
    gemini(draft(**bad))
    assert start(client, document_id).status_code == 502


def test_weak_topics(client, document_id, gemini):
    def play(topic, right):
        gemini(*[draft(topic)] * len(right))
        answer(client, start(client, document_id).json(), right)

    play("Paging", [True, True, True, False])  # 75 percent
    play("Deadlock", [True, False, False])  # 33 percent
    play("Kernel", [False, False])  # Too few answers to judge
    play("Threads", [True, True, True, False, False])  # Exactly 60 percent
    topics = client.get("/topics").json()
    assert [(t["topic"], t["percent"], t["status"]) for t in topics] == [
        ("Deadlock", 33, "weak"),
        ("Kernel", 0, "new"),
        ("Threads", 60, "good"),
        ("Paging", 75, "good"),
    ]


def test_topic_names_are_reused(client, document_id, gemini):
    prompts = gemini(draft("Deadlock"))
    answer(client, start(client, document_id).json(), [True])
    gemini(draft("deadlock"))
    answer(client, start(client, document_id).json(), [True])
    assert "<known_topics>\nDeadlock\n" in prompts[-1]
    assert [(t["topic"], t["answered"]) for t in client.get("/topics").json()] == [("Deadlock", 2)]


def test_right_answer_moves_around(client, document_id, gemini):
    gemini(*[draft()] * settings.quiz_questions)
    for _ in range(8):
        start(client, document_id)
    with db.SessionLocal() as session:
        assert len({q.correct_option for q in session.query(QuizQuestion)}) > 1


def test_quiz_is_private_and_deleted_with_its_document(client, document_id, gemini):
    gemini(draft())
    body = start(client, document_id).json()
    other = {"Authorization": f"Bearer {sign_up(client, 'ravi@example.com').json()['token']}"}
    assert client.post("/quizzes", json={"document_id": document_id}, headers=other).status_code == 404
    url = f"/quizzes/{body['id']}/answers"
    assert client.post(url, json={"answers": {}}, headers=other).status_code == 404

    answer(client, body, [True])
    assert client.get("/topics", headers=other).json() == []
    assert client.delete(f"/documents/{document_id}").status_code == 204
    assert client.get("/topics").json() == []
    with db.SessionLocal() as session:
        assert session.query(Quiz).count() == session.query(QuizQuestion).count() == 0

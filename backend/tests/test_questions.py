"""Questions and answers. Gemini is replaced by small fakes, so these tests check
our own code: search, page numbers, privacy and errors. They do not measure accuracy."""

import json

import pytest

from app.auth import get_current_user_id
from app.config import settings
from app.errors import AppError
from app.main import app
from app.services import answer, retrieval
from tests.test_documents import upload

TOPICS = ["deadlock", "paging", "kernel"]


def fake_vector(text):
    return [float(topic in text.lower()) for topic in TOPICS]


@pytest.fixture
def gemini(monkeypatch):
    """Records every call. Set reply to choose what the model says."""

    class Fake:
        reply = {"found": True, "answer": "Yes.", "sources": [1]}
        embedded = []
        prompts = []

    fake = Fake()
    fake.embedded, fake.prompts = [], []

    def embed(texts):
        fake.embedded.append(texts)
        return [fake_vector(text) for text in texts]

    def generate(system_instruction, prompt, schema=None):
        fake.prompts.append(prompt)
        return fake.reply if isinstance(fake.reply, str) else json.dumps(fake.reply)

    monkeypatch.setattr(retrieval, "embed_texts", embed)
    monkeypatch.setattr(answer, "generate_text", generate)
    return fake


def ask(client, question, document_id=None):
    return client.post("/questions", json={"question": question, "document_id": document_id})


def test_answer_has_the_right_page(client, make_pdf, gemini):
    upload(client, make_pdf(["About paging", "About deadlock", "About kernel"]), "os.pdf")
    body = ask(client, "What is deadlock?").json()
    assert body["found"] is True
    assert [(s["filename"], s["page_number"], s["text"]) for s in body["sources"]] == [
        ("os.pdf", 2, "About deadlock")
    ]


def test_unrelated_question_never_reaches_the_model(client, make_pdf, gemini):
    upload(client, make_pdf(["About paging"]))
    body = ask(client, "Who won the world cup?").json()
    assert body == {"text": answer.NOT_FOUND, "found": False, "sources": []}
    assert gemini.prompts == []


@pytest.mark.parametrize(
    "reply",
    [
        {"found": False, "answer": "", "sources": []},
        {"found": True, "answer": "Made up", "sources": []},
        {"found": True, "answer": "Made up", "sources": [99, 0, -1]},
        {"found": True, "answer": " ", "sources": [1]},
    ],
)
def test_answers_without_a_real_source_are_rejected(client, make_pdf, gemini, reply):
    upload(client, make_pdf(["About paging"]))
    gemini.reply = reply
    body = ask(client, "What is paging?").json()
    assert body["found"] is False
    assert body["text"] == answer.NOT_FOUND


def test_bad_json_gives_a_clear_error(client, make_pdf, gemini):
    upload(client, make_pdf(["About paging"]))
    gemini.reply = "not json"
    assert ask(client, "What is paging?").status_code == 502


def test_can_search_one_document(client, make_pdf, gemini):
    first = upload(client, make_pdf(["About paging one"]), "one.pdf").json()["id"]
    upload(client, make_pdf(["About paging two"]), "two.pdf")
    ask(client, "What is paging?", first)
    assert "paging one" in gemini.prompts[-1] and "paging two" not in gemini.prompts[-1]
    ask(client, "What is paging?")
    assert "paging one" in gemini.prompts[-1] and "paging two" in gemini.prompts[-1]


def test_other_users_notes_are_never_searched(client, make_pdf, gemini):
    document_id = upload(client, make_pdf(["About paging"])).json()["id"]
    app.dependency_overrides[get_current_user_id] = lambda: 2
    try:
        assert ask(client, "What is paging?").json()["found"] is False
        assert ask(client, "What is paging?", document_id).status_code == 404
        assert gemini.prompts == []
    finally:
        app.dependency_overrides.clear()


def test_chunks_are_embedded_once_and_continue_after_a_limit(client, make_pdf, gemini, monkeypatch):
    monkeypatch.setattr(retrieval, "BATCH_SIZE", 1)
    working = retrieval.embed_texts
    calls = []

    def fail_on_second(texts):
        calls.append(texts)
        if len(calls) == 2:
            raise AppError(429, "limit")
        return working(texts)

    monkeypatch.setattr(retrieval, "embed_texts", fail_on_second)
    upload(client, make_pdf(["About paging", "About deadlock"]))
    assert ask(client, "What is paging?").status_code == 429
    assert ask(client, "What is paging?").status_code == 200
    assert ask(client, "What is paging?").status_code == 200

    stored = [texts[0] for texts in gemini.embedded if texts[0].startswith("title:")]
    assert stored == [
        "title: notes.pdf | text: About paging",
        "title: notes.pdf | text: About deadlock",
    ]


def test_only_the_best_chunks_are_used(client, make_pdf, gemini, monkeypatch):
    monkeypatch.setattr(settings, "search_results", 1)
    upload(client, make_pdf(["paging and deadlock and kernel", "only paging"]))
    ask(client, "What is paging?")
    assert "only paging" in gemini.prompts[-1] and "deadlock" not in gemini.prompts[-1]


@pytest.mark.parametrize("question", ["", "   ", "x" * 501])
def test_rejects_empty_or_long_questions(client, gemini, question):
    assert ask(client, question).status_code == 422

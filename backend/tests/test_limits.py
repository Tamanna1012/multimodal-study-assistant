from datetime import datetime, timedelta, timezone

import pytest

from app import db
from app.config import settings
from app.models import AiRequest
from app.routes import documents
from tests.conftest import sign_up
from tests.test_documents import upload


@pytest.fixture
def ids(client, make_pdf, monkeypatch):
    """Three documents that each need a summary."""
    monkeypatch.setattr(documents, "summarise", lambda pages: "A summary")
    return [upload(client, make_pdf(["text"])).json()["id"] for _ in range(3)]


def summarise(client, document_id, **options):
    return client.post(f"/documents/{document_id}/summary", **options).status_code


def test_user_limit_but_saved_summaries_stay_free(client, ids, monkeypatch):
    monkeypatch.setattr(settings, "daily_requests_per_user", 2)
    assert [summarise(client, i) for i in ids] == [200, 200, 429]
    assert summarise(client, ids[0]) == 200


def test_one_user_does_not_use_up_another_users_limit(client, ids, make_pdf, monkeypatch):
    monkeypatch.setattr(settings, "daily_requests_per_user", 1)
    assert [summarise(client, i) for i in ids[:2]] == [200, 429]
    client.headers["Authorization"] = f"Bearer {sign_up(client, 'ravi@example.com').json()['token']}"
    other = upload(client, make_pdf(["text"])).json()["id"]
    assert summarise(client, other) == 200
    monkeypatch.setattr(settings, "daily_requests_total", 2)
    monkeypatch.setattr(settings, "daily_requests_per_user", 10)
    other = upload(client, make_pdf(["text"])).json()["id"]
    assert summarise(client, other) == 429


def test_limit_starts_again_each_day(client, ids, monkeypatch):
    monkeypatch.setattr(settings, "daily_requests_per_user", 1)
    summarise(client, ids[0])
    with db.SessionLocal() as session:
        session.query(AiRequest).one().created_at = datetime.now(timezone.utc) - timedelta(days=1)
        session.commit()
    assert summarise(client, ids[1]) == 200

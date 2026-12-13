from datetime import datetime, timedelta, timezone

import jwt
import pytest

from app import auth, db
from app.config import settings
from app.models import User
from tests.conftest import sign_up
from tests.test_documents import upload


def log_in(client, email="asha@example.com", password="correct horse"):
    return client.post("/users/login", json={"email": email, "password": password})


def me(client, token):
    return client.get("/users/me", headers={"Authorization": f"Bearer {token}"})


def test_sign_up_then_log_in(visitor):
    assert sign_up(visitor, "Asha@Example.com").status_code == 201
    response = log_in(visitor, "ASHA@example.com")
    assert response.status_code == 200
    assert me(visitor, response.json()["token"]).json() == {"email": "asha@example.com"}


def test_password_is_not_stored(visitor):
    sign_up(visitor)
    with db.SessionLocal() as session:
        stored = session.query(User).one().password_hash
    assert stored.startswith("$argon2id$") and "correct horse" not in stored


def test_each_email_has_one_account(visitor):
    sign_up(visitor)
    assert sign_up(visitor, "ASHA@example.com").status_code == 409


@pytest.mark.parametrize("email, password", [("not an email", "long enough"), ("a@example.com", "short")])
def test_bad_sign_up(visitor, email, password):
    assert sign_up(visitor, email, password).status_code == 422


def test_wrong_email_and_wrong_password_look_the_same(visitor):
    sign_up(visitor)
    wrong_password = log_in(visitor, password="wrong password")
    wrong_email = log_in(visitor, email="nobody@example.com")
    assert wrong_password.status_code == wrong_email.status_code == 401
    assert wrong_password.json() == wrong_email.json()


def test_guessing_is_blocked_then_allowed_later(visitor, monkeypatch):
    sign_up(visitor)
    for _ in range(auth.MAX_FAILURES):
        assert log_in(visitor, password="wrong").status_code == 401
    assert log_in(visitor).status_code == 429
    monkeypatch.setattr(auth, "FAILURE_WINDOW", 0)
    assert log_in(visitor).status_code == 200


@pytest.mark.parametrize(
    "method, path",
    [
        ("GET", "/documents"),
        ("POST", "/documents"),
        ("POST", "/documents/photos"),
        ("POST", "/documents/audio"),
        ("GET", "/documents/1/pages"),
        ("POST", "/documents/1/summary"),
        ("DELETE", "/documents/1"),
        ("POST", "/questions"),
        ("POST", "/quizzes"),
        ("POST", "/quizzes/1/answers"),
        ("GET", "/topics"),
        ("GET", "/users/me"),
    ],
)
def test_everything_private_needs_a_login(visitor, method, path):
    assert visitor.request(method, path).status_code == 401


def test_bad_tokens_are_rejected(visitor):
    sign_up(visitor)
    later = datetime.now(timezone.utc) + timedelta(hours=1)
    earlier = datetime.now(timezone.utc) - timedelta(hours=1)
    secret = settings.jwt_secret
    bad_tokens = [
        "nonsense",
        jwt.encode({"sub": "1", "exp": later}, "x" * 40, "HS256"),  # Signed by someone else
        jwt.encode({"sub": "1", "exp": later}, None, "none"),  # Not signed
        jwt.encode({"sub": "1", "exp": earlier}, secret, "HS256"),  # Too old
        jwt.encode({"sub": "1"}, secret, "HS256"),  # Never ends
        jwt.encode({"sub": "99", "exp": later}, secret, "HS256"),  # Unknown user
    ]
    assert [me(visitor, token).status_code for token in bad_tokens] == [401] * 6


def test_two_users_have_separate_files(client, make_pdf):
    document_id = upload(client, make_pdf(["Private"])).json()["id"]
    other = {"Authorization": f"Bearer {sign_up(client, 'ravi@example.com').json()['token']}"}
    assert client.get("/documents", headers=other).json() == []
    assert client.get(f"/documents/{document_id}/pages", headers=other).status_code == 404
    assert client.delete(f"/documents/{document_id}", headers=other).status_code == 404
    assert len(client.get("/documents").json()) == 1

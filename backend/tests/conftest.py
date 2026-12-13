"""Shared test tools. Tests use a temporary database and never call Gemini."""

import io
import os

# Set before importing the app, so tests can never touch the real database or key.
os.environ["DATABASE_URL"] = "sqlite://"
os.environ["GEMINI_API_KEY"] = "test-key"
os.environ["JWT_SECRET"] = "only-for-tests-" + "x" * 32

import pytest
from fastapi.testclient import TestClient
from reportlab.pdfgen import canvas
from sqlalchemy import StaticPool, create_engine
from sqlalchemy.orm import sessionmaker

from app import auth, db, main


@pytest.fixture
def visitor(monkeypatch):
    """A browser that is not logged in."""
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    sessions = sessionmaker(bind=engine)
    monkeypatch.setattr(main, "engine", engine)
    monkeypatch.setattr(db, "SessionLocal", sessions)
    with TestClient(main.app) as test_client:
        yield test_client
    auth.failures.clear()


def sign_up(test_client, email="asha@example.com", password="correct horse"):
    return test_client.post("/users", json={"email": email, "password": password})


@pytest.fixture
def client(visitor):
    """A browser that is logged in."""
    visitor.headers["Authorization"] = f"Bearer {sign_up(visitor).json()['token']}"
    return visitor


@pytest.fixture
def make_pdf():
    def _make_pdf(pages: list[str], password: str | None = None) -> bytes:
        buffer = io.BytesIO()
        pdf = canvas.Canvas(buffer, encrypt=password)
        for text in pages:
            pdf.drawString(72, 720, text)
            pdf.showPage()
        pdf.save()
        return buffer.getvalue()

    return _make_pdf

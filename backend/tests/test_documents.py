from app.auth import get_current_user_id
from app.config import settings
from app.errors import AppError
from app.main import app
from app.models import Page
from app.routes import documents


def upload(client, data, name="notes.pdf"):
    return client.post("/documents", files={"file": (name, data, "application/pdf")})


def test_upload_keeps_pages_in_order(client, make_pdf):
    from app import db

    response = upload(client, make_pdf(["Page one text", "", "Page three text"]))
    assert response.status_code == 201
    assert response.json()["page_count"] == 3
    assert response.json()["pages_without_text"] == 1

    with db.SessionLocal() as session:
        pages = session.query(Page).order_by(Page.page_number).all()
    assert [(p.page_number, p.text) for p in pages] == [
        (1, "Page one text"),
        (2, ""),
        (3, "Page three text"),
    ]


def test_rejects_wrong_type_even_if_named_pdf(client):
    response = upload(client, b"just some words")
    assert response.status_code == 415
    assert "not a PDF" in response.json()["detail"]


def test_rejects_damaged_pdf(client):
    assert upload(client, b"%PDF-1.7 broken").status_code == 422


def test_rejects_password_pdf(client, make_pdf):
    response = upload(client, make_pdf(["secret"], password="abc"))
    assert response.status_code == 422
    assert "password" in response.json()["detail"]


def test_rejects_pdf_without_text(client, make_pdf):
    response = upload(client, make_pdf(["", ""]))
    assert response.status_code == 422
    assert "scanned" in response.json()["detail"]


def test_rejects_big_file(client, make_pdf, monkeypatch):
    monkeypatch.setattr(settings, "max_pdf_mb", 1)
    response = upload(client, make_pdf(["hello"]) + b"0" * 1024 * 1024)
    assert response.status_code == 413


def test_page_limit(client, make_pdf, monkeypatch):
    monkeypatch.setattr(settings, "max_pdf_pages", 2)
    assert upload(client, make_pdf(["a", "b"])).status_code == 201
    assert upload(client, make_pdf(["a", "b", "c"])).status_code == 413


def test_summary_is_saved_and_reused(client, make_pdf, monkeypatch):
    calls = []
    monkeypatch.setattr(documents, "summarise", lambda pages: calls.append(pages) or "A summary")
    document_id = upload(client, make_pdf(["one", "two"])).json()["id"]

    for _ in range(2):
        response = client.post(f"/documents/{document_id}/summary")
        assert response.json()["summary"] == "A summary"
    assert calls == [["one", "two"]]


def test_failed_summary_keeps_document(client, make_pdf, monkeypatch):
    def fail(pages):
        raise AppError(429, "limit")

    monkeypatch.setattr(documents, "summarise", fail)
    document_id = upload(client, make_pdf(["one"])).json()["id"]
    assert client.post(f"/documents/{document_id}/summary").status_code == 429
    assert client.get("/documents").json()[0]["summary"] is None


def test_delete_removes_document_and_pages(client, make_pdf):
    from app import db

    document_id = upload(client, make_pdf(["one"])).json()["id"]
    assert client.delete(f"/documents/{document_id}").status_code == 204
    assert client.get("/documents").json() == []
    with db.SessionLocal() as session:
        assert session.query(Page).count() == 0


def test_other_users_cannot_see_or_delete(client, make_pdf):
    document_id = upload(client, make_pdf(["mine"])).json()["id"]
    app.dependency_overrides[get_current_user_id] = lambda: 2
    try:
        assert client.get("/documents").json() == []
        assert client.post(f"/documents/{document_id}/summary").status_code == 404
        assert client.delete(f"/documents/{document_id}").status_code == 404
    finally:
        app.dependency_overrides.clear()

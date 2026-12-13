"""Check what happens when Gemini fails. A fake client replaces the real one."""

from types import SimpleNamespace

import pytest

from app.config import settings
from app.errors import AppError
from app.services import gemini


class FakeApiError(Exception):
    def __init__(self, status_code):
        self.status_code = status_code


def answer(text, status="completed"):
    return SimpleNamespace(output_text=text, status=status)


@pytest.fixture
def fake_gemini(monkeypatch):
    """Give a list of results. Returns the list of models that were asked."""

    def _fake(results):
        models = []

        def create(**request):
            models.append(request["model"])
            result = results[len(models) - 1]
            if isinstance(result, Exception):
                raise result
            return result

        client = SimpleNamespace(interactions=SimpleNamespace(create=create))
        monkeypatch.setattr(gemini, "get_client", lambda: client)
        return models

    return _fake


def test_uses_main_model(fake_gemini):
    models = fake_gemini([answer("hello")])
    assert gemini.generate_text("rules", "notes") == "hello"
    assert models == [settings.gemini_model]


@pytest.mark.parametrize(
    "problem", [FakeApiError(429), FakeApiError(503), TimeoutError(), answer(""), answer("cut", "incomplete")]
)
def test_falls_back_to_backup_model(fake_gemini, problem):
    models = fake_gemini([problem, answer("from backup")])
    assert gemini.generate_text("rules", "notes") == "from backup"
    assert models == [settings.gemini_model, settings.gemini_backup_model]


@pytest.mark.parametrize("gemini_status, our_status", [(429, 429), (503, 503)])
def test_both_models_fail(fake_gemini, gemini_status, our_status):
    fake_gemini([FakeApiError(gemini_status), FakeApiError(gemini_status)])
    with pytest.raises(AppError) as error:
        gemini.generate_text("rules", "notes")
    assert error.value.status_code == our_status


def test_bad_key_does_not_try_backup(fake_gemini):
    models = fake_gemini([FakeApiError(400)])
    with pytest.raises(AppError) as error:
        gemini.generate_text("rules", "notes")
    assert error.value.status_code == 502
    assert len(models) == 1


def fake_embedder(monkeypatch, result):
    calls = []

    def embed_content(**request):
        calls.append(request)
        if isinstance(result, Exception):
            raise result
        return SimpleNamespace(embeddings=[SimpleNamespace(values=v) for v in result])

    client = SimpleNamespace(models=SimpleNamespace(embed_content=embed_content))
    monkeypatch.setattr(gemini, "get_client", lambda: client)
    return calls


def test_each_text_gets_its_own_vector(monkeypatch):
    calls = fake_embedder(monkeypatch, [[1.0], [2.0]])
    assert gemini.embed_texts(["a", "b"]) == [[1.0], [2.0]]
    assert [content.parts[0].text for content in calls[0]["contents"]] == ["a", "b"]


def test_merged_vectors_are_rejected(monkeypatch):
    fake_embedder(monkeypatch, [[1.0]])
    with pytest.raises(AppError):
        gemini.embed_texts(["a", "b"])


def test_embedding_limit_is_explained(monkeypatch):
    fake_embedder(monkeypatch, FakeApiError(429))
    with pytest.raises(AppError) as error:
        gemini.embed_texts(["a"])
    assert error.value.status_code == 429

"""Photos. Gemini is faked, so these tests do not measure how well it reads handwriting."""

import base64
import io
import json

import pytest
from PIL import Image

from app.config import settings
from app.services import photos


def make_photo(width=300, height=200, kind="JPEG", rotation=None):
    image = Image.new("RGB", (width, height), "white")
    output = io.BytesIO()
    exif = Image.Exif()
    if rotation:
        exif[0x0112] = rotation
    image.save(output, kind, exif=exif)
    return output.getvalue()


def upload(client, *files):
    return client.post("/documents/photos", files=[("files", (f"{n}.jpg", f)) for n, f in enumerate(files)])


@pytest.fixture
def reply(monkeypatch):
    """Choose what Gemini says with reply(...). Returns the prompts it was sent."""
    prompts = []

    def _reply(*photo_texts):
        def generate(system_instruction, prompt, schema=None):
            prompts.append(prompt)
            return json.dumps({"photos": [{"photo": n, "text": t} for n, t in photo_texts]})

        monkeypatch.setattr(photos, "generate_text", generate)
        return prompts

    return _reply


def test_photos_become_numbered_pages(client, reply):
    prompts = reply((2, "Second"), (1, "First"))  # Order from Gemini must not matter.
    response = upload(client, make_photo(), make_photo(kind="PNG"))
    assert response.status_code == 201
    assert response.json()["kind"] == "photo"
    assert len(prompts) == 1

    pages = client.get(f"/documents/{response.json()['id']}/pages").json()
    assert pages == [{"page_number": 1, "text": "First"}, {"page_number": 2, "text": "Second"}]


def test_one_unreadable_photo_is_counted(client, reply):
    reply((1, "Good"), (2, ""))
    assert upload(client, make_photo(), make_photo()).json()["pages_without_text"] == 1


def test_no_writing_is_explained(client, reply):
    reply((1, " "))
    response = upload(client, make_photo())
    assert response.status_code == 422
    assert client.get("/documents").json() == []


@pytest.mark.parametrize("texts", [[(1, "a")], [(1, "a"), (3, "b")], []])
def test_wrong_photo_numbers_are_rejected(client, reply, texts):
    reply(*texts)
    assert upload(client, make_photo(), make_photo()).status_code == 502


def test_bad_files_never_reach_gemini(client, reply, monkeypatch):
    prompts = reply()
    assert upload(client, make_photo(), b"not a photo").status_code == 415
    assert upload(client, *[make_photo()] * (settings.max_photos + 1)).status_code == 413
    monkeypatch.setattr(photos, "MAX_PIXELS", 100)
    assert upload(client, make_photo(kind="PNG")).status_code == 413
    monkeypatch.setattr(settings, "max_photo_mb", 0)
    assert upload(client, make_photo()).status_code == 413
    assert prompts == []


def test_photo_is_turned_and_made_smaller():
    small = Image.open(io.BytesIO(photos.prepare_photo(make_photo(4000, 3000, rotation=6))))
    assert small.size == (1500, 2000)  # Rotation 6 means the phone was held upright.


def test_photo_is_sent_as_an_image(client, reply):
    prompts = reply((1, "Text"))
    upload(client, make_photo())
    label, image = prompts[0]
    assert label["text"] == "Photo 1:"
    assert base64.b64decode(image["data"]).startswith(b"\xff\xd8")

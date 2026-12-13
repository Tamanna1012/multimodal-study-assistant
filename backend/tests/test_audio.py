"""Audio. Gemini is faked, so these tests do not measure transcription quality."""

from types import SimpleNamespace

import pytest

from app.config import settings
from app.errors import AppError
from app.services import audio, gemini
from app.services.audio import find_audio_type, group_by_minute
from app.services.gemini import Word

MP3 = b"ID3" + b"0" * 100


def upload(client, data=MP3):
    return client.post("/documents/audio", files={"file": ("lecture.mp3", data)})


def test_parts_start_at_a_minute_and_end_with_a_sentence():
    words = [
        Word(5, "First"),
        Word(58, "idea"),
        Word(61, "ends."),
        Word(63, "Second"),
        Word(64, "idea."),
        Word(200, "Later."),
    ]
    assert group_by_minute(words) == {
        1: "First idea ends.",
        2: "Second idea.",
        4: "Later.",
    }


def test_long_sentence_is_still_split_and_nothing_is_lost():
    words = [Word(second, f"w{second}") for second in range(600)]
    parts = group_by_minute(words)
    assert list(parts) == [1, 3, 5, 7, 9]
    assert " ".join(parts.values()).split() == [word.text for word in words]


def test_audio_is_saved_with_minutes(client, monkeypatch):
    monkeypatch.setattr(audio, "transcribe_audio", lambda *_: [Word(0, "Hello."), Word(130, "Bye.")])
    body = upload(client).json()
    assert (body["kind"], body["page_count"]) == ("audio", 3)
    pages = client.get(f"/documents/{body['id']}/pages").json()
    assert pages == [{"page_number": 1, "text": "Hello."}, {"page_number": 3, "text": "Bye."}]


def test_silence_is_explained(client, monkeypatch):
    monkeypatch.setattr(audio, "transcribe_audio", lambda *_: [])
    assert upload(client).status_code == 422


def test_wrong_type_and_big_files(client, monkeypatch):
    assert upload(client, b"%PDF-1.7 hello world").status_code == 415
    monkeypatch.setattr(settings, "max_audio_mb", 0)
    assert upload(client).status_code == 413


@pytest.mark.parametrize(
    "data, expected",
    [
        (b"RIFF0000WAVEfmt ", "audio/wav"),
        (b"\x00\x00\x00\x20ftypM4A ", "audio/m4a"),
        (b"\xff\xfb\x90\x00", "audio/mp3"),
        (b"\xff\xf1\x50\x80", "audio/aac"),
        (b"OggS0000", "audio/ogg"),
    ],
)
def test_finds_audio_type(data, expected):
    assert find_audio_type(data) == expected


class FakeAudioClient:
    def __init__(self, result):
        self.result, self.deleted = result, []
        self.files = SimpleNamespace(
            upload=lambda **_: SimpleNamespace(name="files/1", uri="uri", state="ACTIVE"),
            delete=lambda name: self.deleted.append(name),
        )
        self.interactions = SimpleNamespace(create=self.create)

    def create(self, **_):
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


def test_reads_word_times_and_deletes_the_upload(monkeypatch):
    note = SimpleNamespace(type="word_info", start_offset="1.500s", text="Hi")
    step = SimpleNamespace(content=[SimpleNamespace(annotations=[note])])
    client = FakeAudioClient(SimpleNamespace(status="completed", steps=[step]))
    monkeypatch.setattr(gemini, "get_client", lambda for_audio: client)
    assert gemini.transcribe_audio(MP3, "audio/mp3") == [Word(1.5, "Hi")]
    assert client.deleted == ["files/1"]


@pytest.mark.parametrize("gemini_status, our_status", [(429, 429), (400, 422), (503, 503)])
def test_upload_is_deleted_after_an_error(monkeypatch, gemini_status, our_status):
    problem = Exception()
    problem.status_code = gemini_status
    client = FakeAudioClient(problem)
    monkeypatch.setattr(gemini, "get_client", lambda for_audio: client)
    with pytest.raises(AppError) as error:
        gemini.transcribe_audio(MP3, "audio/mp3")
    assert error.value.status_code == our_status
    assert client.deleted == ["files/1"]

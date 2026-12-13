from app.services.chunking import CHUNK_SIZE, split_text


def test_short_text_is_one_chunk():
    assert split_text("A short page.") == ["A short page."]
    assert split_text("") == []


def test_long_text_loses_nothing():
    words = [f"word{number}" for number in range(1500)]
    chunks = split_text(" ".join(words))
    assert len(chunks) > 1
    assert all(len(chunk) <= CHUNK_SIZE for chunk in chunks)
    assert set(words) <= set(" ".join(chunks).split())


def test_neighbours_overlap():
    chunks = split_text(" ".join(f"word{number}" for number in range(400)))
    assert chunks[1].split()[1] in chunks[0].split()


def test_text_without_spaces_still_ends():
    chunks = split_text("x" * 5000)
    assert all(len(chunk) <= CHUNK_SIZE for chunk in chunks)

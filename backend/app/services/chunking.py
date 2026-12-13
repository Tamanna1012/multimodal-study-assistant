"""Cut page text into small overlapping pieces, called chunks."""

CHUNK_SIZE = 1000  # characters, roughly 200 words
OVERLAP = 150  # repeated text, so an idea cut at a border is whole in one chunk


def split_text(text: str) -> list[str]:
    """Split one page. We never join pages, so each chunk has one page number."""
    chunks = []
    start = 0
    while start < len(text):
        end = min(start + CHUNK_SIZE, len(text))
        if end < len(text):
            end = find_break(text, start, end)
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end == len(text):
            break
        start = end - OVERLAP
    return chunks


def find_break(text: str, start: int, end: int) -> int:
    """Prefer to cut after a paragraph, then a sentence, a line or a word."""
    earliest = start + CHUNK_SIZE // 2
    for separator in ("\n\n", ". ", "\n", " "):
        position = text.rfind(separator, earliest, end)
        if position != -1:
            return position + len(separator)
    return end

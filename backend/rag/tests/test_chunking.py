import pytest

from rag.services.chunking import chunk_text


def test_short_text_is_one_chunk():
    assert chunk_text("Hello world.", chunk_size=100, overlap=10) == ["Hello world."]


def test_empty_text_gives_no_chunks():
    assert chunk_text("   \n\n ", 100, 10) == []


def test_chunks_respect_size_limit():
    text = "\n\n".join(f"Paragraph {i}. " + "word " * 60 for i in range(20))
    chunks = chunk_text(text, chunk_size=300, overlap=50)
    assert len(chunks) > 5
    assert all(len(c) <= 300 for c in chunks)


def test_chunks_overlap_so_context_is_not_lost():
    sentences = " ".join(f"Sentence number {i} is here." for i in range(60))
    chunks = chunk_text(sentences, chunk_size=200, overlap=60)
    for prev, nxt in zip(chunks, chunks[1:]):
        tail_words = prev.split()[-3:]
        assert any(w in nxt for w in tail_words)


def test_very_long_word_is_hard_split():
    chunks = chunk_text("x" * 1000, chunk_size=300, overlap=0)
    assert all(len(c) <= 300 for c in chunks)
    assert "".join(chunks) == "x" * 1000


@pytest.mark.parametrize("size,overlap", [(0, 0), (100, 100), (100, -1)])
def test_invalid_settings_raise(size, overlap):
    with pytest.raises(ValueError):
        chunk_text("text", size, overlap)

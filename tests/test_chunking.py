import pytest

from mcp_server.chunking import chunk_text


def test_empty_text_returns_no_chunks():
    assert chunk_text("") == []
    assert chunk_text("   ") == []


def test_short_text_returns_single_chunk():
    chunks = chunk_text("Hello world.", chunk_size=800, chunk_overlap=120)
    assert len(chunks) == 1
    assert chunks[0].text == "Hello world."
    assert chunks[0].index == 0


def test_long_text_splits_into_multiple_chunks():
    paragraph = "This is a sentence about apples. " * 100  # ~3400 chars
    chunks = chunk_text(paragraph, chunk_size=500, chunk_overlap=50)
    assert len(chunks) > 1
    for chunk in chunks:
        # Overlap can push slightly past chunk_size; just ensure no runaway growth.
        assert len(chunk.text) <= 500 + 50 + 10


def test_chunks_are_indexed_sequentially():
    paragraph = "Sentence number. " * 200
    chunks = chunk_text(paragraph, chunk_size=300, chunk_overlap=30)
    assert [c.index for c in chunks] == list(range(len(chunks)))


def test_overlap_carries_tail_of_previous_chunk():
    text = "AAAA BBBB CCCC DDDD EEEE FFFF GGGG HHHH"
    chunks = chunk_text(text, chunk_size=15, chunk_overlap=5)
    assert len(chunks) > 1
    # The start of chunk[1] should contain a fragment from the end of chunk[0].
    assert chunks[0].text[-5:].strip() in chunks[1].text


def test_overlap_must_be_smaller_than_chunk_size():
    with pytest.raises(ValueError):
        chunk_text("some text", chunk_size=100, chunk_overlap=100)


def test_single_word_longer_than_chunk_size_is_hard_split():
    text = "x" * 50
    chunks = chunk_text(text, chunk_size=10, chunk_overlap=2)
    assert len(chunks) > 1
    assert "".join(c.text for c in chunks).replace(" ", "").count("x") >= 50

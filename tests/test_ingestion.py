import pytest

from mcp_server.ingestion import ingest_file, load_text


def test_load_text_reads_txt_file(tmp_path):
    path = tmp_path / "notes.txt"
    path.write_text("hello world")
    assert load_text(path) == "hello world"


def test_load_text_reads_markdown_file(tmp_path):
    path = tmp_path / "notes.md"
    path.write_text("# Heading\n\nBody text")
    assert load_text(path) == "# Heading\n\nBody text"


def test_load_text_rejects_unsupported_extension(tmp_path):
    path = tmp_path / "notes.docx"
    path.write_text("irrelevant")
    with pytest.raises(ValueError):
        load_text(path)


def test_ingest_file_missing_path_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        ingest_file(tmp_path / "does_not_exist.txt")


def test_ingest_file_rejects_empty_document(tmp_path):
    path = tmp_path / "empty.txt"
    path.write_text("   ")
    with pytest.raises(ValueError):
        ingest_file(path)


def test_ingest_file_chunks_and_indexes(tmp_path, isolated_vector_store):
    path = tmp_path / "doc.txt"
    path.write_text("Sentence about cats. " * 100)

    result = ingest_file(path)

    assert result["source"] == "doc.txt"
    assert result["chunks_indexed"] > 0
    assert isolated_vector_store.list_documents()[0]["source"] == "doc.txt"

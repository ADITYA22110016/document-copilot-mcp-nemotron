"""Load a document from disk, chunk it, and index it into the vector store."""
import uuid
from pathlib import Path

from pypdf import PdfReader

from config import settings
from mcp_server.chunking import chunk_text
from mcp_server.vector_store import add_chunks

SUPPORTED_SUFFIXES = {".pdf", ".txt", ".md"}


def _read_pdf(path: Path) -> str:
    reader = PdfReader(str(path))
    return "\n\n".join(page.extract_text() or "" for page in reader.pages)


def _read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="ignore")


def load_text(path: Path) -> str:
    if path.suffix.lower() == ".pdf":
        return _read_pdf(path)
    if path.suffix.lower() in {".txt", ".md"}:
        return _read_text(path)
    raise ValueError(f"Unsupported file type: {path.suffix}. Supported: {sorted(SUPPORTED_SUFFIXES)}")


def ingest_file(path: Path) -> dict:
    """Load, chunk, and index a single file. Returns ingestion metadata."""
    if not path.exists():
        raise FileNotFoundError(f"File not found: {path}")

    text = load_text(path)
    if not text.strip():
        raise ValueError(f"No extractable text in {path.name} (empty or scanned/image-only PDF)")

    chunks = chunk_text(text, chunk_size=settings.chunk_size, chunk_overlap=settings.chunk_overlap)
    doc_id = uuid.uuid4().hex[:12]
    indexed = add_chunks(doc_id=doc_id, source=path.name, chunks=[c.text for c in chunks])

    return {"doc_id": doc_id, "source": path.name, "chunks_indexed": indexed}

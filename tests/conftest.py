"""Shared fixtures.

Tests that touch the vector store use a deterministic hash-based fake embedder
instead of downloading the real sentence-transformers model — that keeps the
suite fast and network-independent while still exercising real Chroma storage
and query logic, which is what actually needs coverage here.
"""
import hashlib

import pytest

from config import settings
from mcp_server import vector_store as vs


def _fake_embed_texts(texts: list[str], input_type: str = "passage") -> list[list[float]]:
    vectors = []
    for text in texts:
        digest = hashlib.md5(text.encode()).digest()
        vectors.append([b / 255.0 for b in digest[:8]])
    return vectors


@pytest.fixture
def isolated_vector_store(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "chroma_dir", str(tmp_path / "chroma"))
    monkeypatch.setattr(vs, "embed_texts", _fake_embed_texts)
    vs._get_collection.cache_clear()
    yield vs
    vs._get_collection.cache_clear()


@pytest.fixture
def isolated_backend_env(tmp_path, monkeypatch):
    """For tests that go through backend/main.py's FastAPI app, which spawns a
    real mcp_server subprocess (a separate process with its own fresh Settings()
    reading real env vars, not the parent's monkeypatched Python object) — so
    isolation needs both: the parent-process settings singleton (used directly
    by the FastAPI routes) AND real env vars (for the child process to inherit).
    """
    chroma_dir = str(tmp_path / "chroma")
    uploads_dir = str(tmp_path / "uploads")

    monkeypatch.setattr(settings, "chroma_dir", chroma_dir)
    monkeypatch.setattr(settings, "uploads_dir", uploads_dir)
    monkeypatch.setattr(settings, "nvidia_api_key", "test-key-not-real")

    monkeypatch.setenv("CHROMA_DIR", chroma_dir)
    monkeypatch.setenv("UPLOADS_DIR", uploads_dir)

    vs._get_collection.cache_clear()
    yield
    vs._get_collection.cache_clear()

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


def _fake_embed_texts(texts: list[str]) -> list[list[float]]:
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

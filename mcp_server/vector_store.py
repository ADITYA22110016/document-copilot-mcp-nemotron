"""Persistent Chroma-backed vector store for document chunks."""
from dataclasses import dataclass
from functools import lru_cache

import chromadb

from config import settings
from mcp_server.embeddings import embed_texts

COLLECTION_NAME = "documents"


@dataclass(frozen=True)
class SearchResult:
    text: str
    doc_id: str
    source: str
    chunk_index: int
    score: float


@lru_cache(maxsize=1)
def _get_collection():
    client = chromadb.PersistentClient(path=str(settings.chroma_path))
    # Embeddings are normalized (see embeddings.py), so request cosine space explicitly —
    # Chroma's default is L2, which would make the `1 - distance` similarity score below wrong.
    return client.get_or_create_collection(COLLECTION_NAME, metadata={"hnsw:space": "cosine"})


def add_chunks(doc_id: str, source: str, chunks: list[str]) -> int:
    if not chunks:
        return 0
    collection = _get_collection()
    ids = [f"{doc_id}::{i}" for i in range(len(chunks))]
    metadatas = [{"doc_id": doc_id, "source": source, "chunk_index": i} for i in range(len(chunks))]
    embeddings = embed_texts(chunks)
    collection.add(ids=ids, documents=chunks, metadatas=metadatas, embeddings=embeddings)
    return len(chunks)


def search(query: str, top_k: int = 5) -> list[SearchResult]:
    collection = _get_collection()
    if collection.count() == 0:
        return []
    top_k = min(top_k, collection.count())
    query_embedding = embed_texts([query], input_type="query")[0]
    results = collection.query(query_embeddings=[query_embedding], n_results=top_k)

    out: list[SearchResult] = []
    docs = results["documents"][0]
    metas = results["metadatas"][0]
    distances = results["distances"][0]
    for text, meta, distance in zip(docs, metas, distances):
        out.append(SearchResult(
            text=text,
            doc_id=meta["doc_id"],
            source=meta["source"],
            chunk_index=meta["chunk_index"],
            score=1 - distance,  # cosine distance -> similarity
        ))
    return out


def list_documents() -> list[dict]:
    collection = _get_collection()
    if collection.count() == 0:
        return []
    all_meta = collection.get()["metadatas"]
    by_doc: dict[str, dict] = {}
    for meta in all_meta:
        doc_id = meta["doc_id"]
        entry = by_doc.setdefault(doc_id, {"doc_id": doc_id, "source": meta["source"], "chunk_count": 0})
        entry["chunk_count"] += 1
    return sorted(by_doc.values(), key=lambda d: d["source"])


def delete_document(doc_id: str) -> int:
    collection = _get_collection()
    existing = collection.get(where={"doc_id": doc_id})
    ids = existing["ids"]
    if ids:
        collection.delete(ids=ids)
    return len(ids)

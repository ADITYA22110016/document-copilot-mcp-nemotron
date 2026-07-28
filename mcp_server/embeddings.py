"""Local embedding model wrapper.

Deliberately local (sentence-transformers) rather than an API call: retrieval
runs on every chunk of every uploaded document, so keeping it free, offline,
and fast matters more than squeezing out a couple points of embedding quality.
Only generation goes through Nemotron.
"""
from functools import lru_cache

from sentence_transformers import SentenceTransformer

from config import settings


@lru_cache(maxsize=1)
def get_embedder() -> SentenceTransformer:
    return SentenceTransformer(settings.embedding_model)


def embed_texts(texts: list[str]) -> list[list[float]]:
    if not texts:
        return []
    model = get_embedder()
    vectors = model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
    return vectors.tolist()

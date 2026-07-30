"""Embedding backend, switchable between local and NVIDIA-hosted.

Local (sentence-transformers) is the default: retrieval runs on every chunk of
every uploaded document, so free/offline/fast matters. But bundling torch +
sentence-transformers makes for a slow-cold-start, memory-hungry container —
a real problem on free-tier hosting. For the deployed FastAPI backend we
instead call NVIDIA's hosted embedding model (same API key already used for
Nemotron chat), keeping that container lightweight and stateless.
Set EMBEDDING_BACKEND=nvidia to switch; local stays the default for dev/Streamlit.
"""
from functools import lru_cache

from config import settings

_NVIDIA_BATCH_SIZE = 32


@lru_cache(maxsize=1)
def _get_local_embedder():
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(settings.embedding_model)


def _embed_local(texts: list[str]) -> list[list[float]]:
    model = _get_local_embedder()
    vectors = model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
    return vectors.tolist()


@lru_cache(maxsize=1)
def _get_nvidia_client():
    from openai import OpenAI

    return OpenAI(base_url=settings.nvidia_base_url, api_key=settings.nvidia_api_key)


def _embed_nvidia(texts: list[str], input_type: str) -> list[list[float]]:
    client = _get_nvidia_client()
    vectors: list[list[float]] = []
    for i in range(0, len(texts), _NVIDIA_BATCH_SIZE):
        batch = texts[i:i + _NVIDIA_BATCH_SIZE]
        response = client.embeddings.create(
            input=batch,
            model=settings.nvidia_embedding_model,
            encoding_format="float",
            extra_body={"input_type": input_type, "truncate": "END"},
        )
        vectors.extend(item.embedding for item in response.data)
    return vectors


def embed_texts(texts: list[str], input_type: str = "passage") -> list[list[float]]:
    """input_type is "passage" when indexing documents, "query" when embedding
    a search query — the NVIDIA e5 model is asymmetric and expects the
    distinction for good retrieval quality. Ignored by the local backend."""
    if not texts:
        return []
    if settings.embedding_backend == "nvidia":
        return _embed_nvidia(texts, input_type=input_type)
    return _embed_local(texts)

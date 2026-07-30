"""Shared settings for both the Streamlit host (app/) and the MCP server (mcp_server/).

Kept at the repo root (rather than inside app/) so the two packages stay siblings
with no cross-import coupling.
"""
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT_DIR / ".env", extra="ignore")

    nvidia_api_key: str = ""
    nemotron_model: str = "nvidia/nemotron-3-nano-30b-a3b"
    nvidia_base_url: str = "https://integrate.api.nvidia.com/v1"

    chroma_dir: str = "data/chroma"
    uploads_dir: str = "data/uploads"
    embedding_model: str = "all-MiniLM-L6-v2"
    embedding_backend: str = "local"  # "local" | "nvidia"
    nvidia_embedding_model: str = "nvidia/nv-embedqa-e5-v5"

    chunk_size: int = 800
    chunk_overlap: int = 120

    max_agent_steps: int = 4

    # Comma-separated list of origins allowed to call the FastAPI backend
    cors_origins: str = "http://localhost:5173"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def chroma_path(self) -> Path:
        path = ROOT_DIR / self.chroma_dir
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def uploads_path(self) -> Path:
        path = ROOT_DIR / self.uploads_dir
        path.mkdir(parents=True, exist_ok=True)
        return path


settings = Settings()

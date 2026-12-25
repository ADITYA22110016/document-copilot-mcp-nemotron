"""Thin wrapper around the NVIDIA-hosted Nemotron chat endpoint (OpenAI-compatible API)."""
from openai import OpenAI
from tenacity import retry, stop_after_attempt, wait_exponential

from config import settings


class NemotronClient:
    def __init__(self):
        if not settings.nvidia_api_key:
            raise RuntimeError(
                "NVIDIA_API_KEY is not set. Copy .env.example to .env and add your key "
                "(get one at https://build.nvidia.com)."
            )
        self._client = OpenAI(base_url=settings.nvidia_base_url, api_key=settings.nvidia_api_key)

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=1, max=8))
    def complete(self, messages: list[dict], temperature: float = 0.3, max_tokens: int = 1024) -> str:
        response = self._client.chat.completions.create(
            model=settings.nemotron_model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            extra_body={"chat_template_kwargs": {"enable_thinking": settings.nemotron_reasoning}},
        )
        return (response.choices[0].message.content or "").strip()

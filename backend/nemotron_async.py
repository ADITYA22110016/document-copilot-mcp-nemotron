"""Async NVIDIA Nemotron client for the FastAPI backend.

Two methods matching the two phases of the streaming agent loop: a fast
non-streaming `decide` call for the JSON tool-decision phase, and a
`stream_answer` async generator for the free-text final answer — only the
phase that's actually free text gets streamed to the client.
"""
from collections.abc import AsyncIterator

from openai import AsyncOpenAI

from config import settings


class AsyncNemotronClient:
    def __init__(self):
        if not settings.nvidia_api_key:
            raise RuntimeError(
                "NVIDIA_API_KEY is not set. Copy .env.example to .env and add your key "
                "(get one at https://build.nvidia.com)."
            )
        self._client = AsyncOpenAI(base_url=settings.nvidia_base_url, api_key=settings.nvidia_api_key)

    async def decide(self, messages: list[dict], max_tokens: int = 400) -> str:
        response = await self._client.chat.completions.create(
            model=settings.nemotron_model,
            messages=messages,
            temperature=0.1,
            max_tokens=max_tokens,
            extra_body={"chat_template_kwargs": {"enable_thinking": settings.nemotron_reasoning}},
        )
        return (response.choices[0].message.content or "").strip()

    async def stream_answer(self, messages: list[dict], max_tokens: int = 1024) -> AsyncIterator[str]:
        stream = await self._client.chat.completions.create(
            model=settings.nemotron_model,
            messages=messages,
            temperature=0.3,
            max_tokens=max_tokens,
            stream=True,
            extra_body={"chat_template_kwargs": {"enable_thinking": settings.nemotron_reasoning}},
        )
        async for chunk in stream:
            if not chunk.choices:
                continue
            delta = chunk.choices[0].delta.content
            if delta:
                yield delta

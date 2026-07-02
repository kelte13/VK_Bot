"""OpenAI-совместимый провайдер (ТЗ §8.2).

Работает с любым эндпоинтом формата /chat/completions:
OpenAI, а также прокси ProxyAPI / VseGPT / OpenRouter (рублёвая оплата).
Async, с таймаутом и ретраями (ТЗ §8.6, §12.1).
"""
from __future__ import annotations

import asyncio

import httpx

from app.generation.base import GenerationError


class OpenAILikeGenerator:
    name = "openai"

    def __init__(
        self,
        api_key: str,
        base_url: str,
        model: str,
        timeout: float = 30.0,
        max_retry: int = 3,
    ) -> None:
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._model = model
        self._timeout = timeout
        self._max_retry = max_retry

    async def complete(self, system_prompt: str, user_prompt: str, *, seed: int | None = None) -> tuple[str, int]:
        payload = {
            "model": self._model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.9,
        }
        if seed is not None:
            payload["seed"] = seed
        headers = {"Authorization": f"Bearer {self._api_key}"}

        last_exc: Exception | None = None
        for attempt in range(self._max_retry):
            try:
                async with httpx.AsyncClient(timeout=self._timeout) as client:
                    resp = await client.post(
                        f"{self._base_url}/chat/completions",
                        json=payload,
                        headers=headers,
                    )
                    resp.raise_for_status()
                    data = resp.json()
                text = data["choices"][0]["message"]["content"].strip()
                tokens = int(data.get("usage", {}).get("total_tokens", 0))
                return text, tokens
            except (httpx.HTTPError, KeyError, ValueError) as exc:
                last_exc = exc
                await asyncio.sleep(min(2**attempt, 8))  # экспоненциальный backoff
        raise GenerationError(f"openai provider failed: {last_exc}")

"""YandexGPT провайдер (ТЗ §8.2, fallback по бизнес-ТЗ §14).

Foundation Models API: POST /foundationModels/v1/completion.
Async, с таймаутом и ретраями.
"""
from __future__ import annotations

import asyncio

import httpx

from app.generation.base import GenerationError

_ENDPOINT = "https://llm.api.cloud.yandex.net/foundationModels/v1/completion"


class YandexGPTGenerator:
    name = "yandex"

    def __init__(
        self,
        api_key: str,
        folder_id: str,
        model: str = "yandexgpt/latest",
        timeout: float = 30.0,
        max_retry: int = 3,
    ) -> None:
        self._api_key = api_key
        self._folder_id = folder_id
        self._model_uri = f"gpt://{folder_id}/{model}"
        self._timeout = timeout
        self._max_retry = max_retry

    async def complete(self, system_prompt: str, user_prompt: str, *, seed: int | None = None) -> tuple[str, int]:
        payload = {
            "modelUri": self._model_uri,
            "completionOptions": {"stream": False, "temperature": 0.8, "maxTokens": "1000"},
            "messages": [
                {"role": "system", "text": system_prompt},
                {"role": "user", "text": user_prompt},
            ],
        }
        headers = {"Authorization": f"Api-Key {self._api_key}"}

        last_exc: Exception | None = None
        for attempt in range(self._max_retry):
            try:
                async with httpx.AsyncClient(timeout=self._timeout) as client:
                    resp = await client.post(_ENDPOINT, json=payload, headers=headers)
                    resp.raise_for_status()
                    data = resp.json()
                alt = data["result"]["alternatives"][0]
                text = alt["message"]["text"].strip()
                tokens = int(data["result"].get("usage", {}).get("totalTokens", 0))
                return text, tokens
            except (httpx.HTTPError, KeyError, ValueError) as exc:
                last_exc = exc
                await asyncio.sleep(min(2**attempt, 8))
        raise GenerationError(f"yandex provider failed: {last_exc}")

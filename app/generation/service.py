"""Сервис генерации: провайдер + fallback + докрутка по валидатору + кэш (ТЗ §8)."""
from __future__ import annotations

import hashlib

from app.config import Settings
from app.domain.models import GenRequest, GenResult
from app.generation.base import GenerationError, TextGenerator
from app.generation.prompt_engine import (
    PROMPT_VERSION,
    build_user_prompt,
    load_system_prompt,
)
from app.generation.providers import (
    OpenAILikeGenerator,
    StubGenerator,
    YandexGPTGenerator,
)
from app.generation.validator import validate_text
from app.logging_conf import get_logger
from app.storage.state_store import StateStore

log = get_logger("generation")

CACHE_TTL = 6 * 3600


def build_provider(name: str, settings: Settings) -> TextGenerator:
    """Фабрика провайдера по имени (ТЗ §8.2)."""
    if name == "openai":
        return OpenAILikeGenerator(
            api_key=settings.llm_api_key,
            base_url=settings.llm_base_url,
            model=settings.llm_model,
            timeout=settings.llm_timeout,
            max_retry=settings.llm_max_retry,
        )
    if name == "yandex":
        return YandexGPTGenerator(
            api_key=settings.yandex_api_key,
            folder_id=settings.yandex_folder_id,
            model=settings.yandex_model,
            timeout=settings.llm_timeout,
            max_retry=settings.llm_max_retry,
        )
    return StubGenerator()


class GenerationService:
    """Оркестрация генерации одного варианта текста с fallback и валидацией."""

    def __init__(
        self,
        primary: TextGenerator,
        fallback: TextGenerator,
        store: StateStore,
        max_retry: int = 3,
    ) -> None:
        self._primary = primary
        self._fallback = fallback
        self._store = store
        self._max_retry = max_retry

    @staticmethod
    def _cache_key(req: GenRequest) -> str:
        raw = f"{req.profession}|{req.description}|{req.audience}|{req.tone}|{req.seed}"
        return "cache:gen:" + hashlib.sha256(raw.encode()).hexdigest()[:16]

    async def _try_provider(
        self, provider: TextGenerator, req: GenRequest
    ) -> str:
        """Один провайдер: генерация + докрутка по валидатору (ТЗ §8.4)."""
        system = load_system_prompt(req.tone)
        hint: str | None = None
        for attempt in range(self._max_retry):
            user = build_user_prompt(req, hint=hint)
            text, _ = await provider.complete(system, user, seed=req.seed)
            result = validate_text(text)
            if result.ok:
                return text
            hint = result.as_hint()
            log.info("validation_retry", provider=provider.name, attempt=attempt, missing=result.missing)
        raise GenerationError(f"{provider.name}: не прошёл валидацию за {self._max_retry} попыток")

    async def generate(self, req: GenRequest) -> GenResult:
        """Генерирует текст: кэш → основной провайдер → fallback (ТЗ §8.2, §8.5)."""
        cache_key = self._cache_key(req)
        cached = await self._store.cache_get(cache_key)
        if cached:
            return GenResult(variants=[cached], model=f"{self._primary.name}:cache", prompt_version=PROMPT_VERSION)

        used_model = self._primary.name
        try:
            text = await self._try_provider(self._primary, req)
        except GenerationError as exc:
            log.warning("primary_failed", error=str(exc))
            used_model = self._fallback.name
            text = await self._try_provider(self._fallback, req)  # пробросит GenerationError наружу

        await self._store.cache_set(cache_key, text, CACHE_TTL)
        return GenResult(variants=[text], model=used_model, prompt_version=PROMPT_VERSION)


def build_generator(settings: Settings, store: StateStore) -> GenerationService:
    return GenerationService(
        primary=build_provider(settings.llm_provider, settings),
        fallback=build_provider(settings.llm_fallback_provider, settings),
        store=store,
        max_retry=settings.llm_max_retry,
    )

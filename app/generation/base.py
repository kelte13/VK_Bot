"""Интерфейс генератора текста и ошибки (ТЗ §8.1)."""
from __future__ import annotations

from typing import Protocol, runtime_checkable

from app.domain.models import GenRequest, GenResult


class GenerationError(Exception):
    """Ошибка генерации (таймаут/недоступность/провал валидации после ретраев)."""


@runtime_checkable
class TextGenerator(Protocol):
    """Контракт провайдера LLM (ТЗ §8.1). Реализуют stub / openai / yandex."""

    name: str

    async def complete(self, system_prompt: str, user_prompt: str, *, seed: int | None = None) -> tuple[str, int]:
        """Вернуть (текст, число_токенов) для одного запроса."""
        ...

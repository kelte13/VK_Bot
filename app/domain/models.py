"""Контракты между слоями (Pydantic DTO, ТЗ §2.2, §5.3, §8.1)."""
from __future__ import annotations

from datetime import datetime, timezone

from pydantic import BaseModel, Field

from app.domain.enums import Audience, CardType, State, Tone


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class DialogState(BaseModel):
    """Состояние диалога пользователя (ТЗ §5.3). Сериализуется в Redis."""

    peer_id: int
    state: State = State.START
    photo_ref: str | None = None          # ключ фото в хранилище
    profession: str | None = None
    description: str | None = None
    audience: Audience | None = None
    last_generation_id: str | None = None
    variants_shown: int = 0
    updated_at: datetime = Field(default_factory=_utcnow)

    def touch(self) -> None:
        self.updated_at = _utcnow()


class GenRequest(BaseModel):
    """Запрос к слою генерации текста (ТЗ §8.1)."""

    profession: str
    description: str | None = None
    audience: Audience
    tone: Tone
    n_variants: int = 1
    seed: int | None = None  # для вариативности «Ещё вариант»


class GenResult(BaseModel):
    """Результат генерации текста (ТЗ §8.1)."""

    variants: list[str]
    model: str
    prompt_version: str = "v1"
    tokens: int = 0


class CardSpec(BaseModel):
    """Запрос к слою рендеринга карточки (ТЗ §9)."""

    card_type: CardType
    text: str
    photo_bytes: bytes | None = None
    hashtag: str = "#ЯВлияю"
    qr_url: str
    vacancies_url: str

    model_config = {"arbitrary_types_allowed": True}


class IncomingMessage(BaseModel):
    """Нормализованное входящее событие VK (ТЗ §7.2)."""

    event_id: str | None = None
    peer_id: int
    text: str = ""
    photo_urls: list[str] = Field(default_factory=list)
    payload: dict | None = None  # payload callback-кнопки (message_event)

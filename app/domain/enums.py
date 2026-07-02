"""Перечисления домена (ТЗ §5)."""
from __future__ import annotations

from enum import Enum


class State(str, Enum):
    """Состояния FSM диалога (ТЗ §5.2)."""

    START = "START"
    WAIT_PHOTO = "WAIT_PHOTO"
    WAIT_PROFESSION = "WAIT_PROFESSION"
    WAIT_DESCRIPTION = "WAIT_DESCRIPTION"
    WAIT_AUDIENCE = "WAIT_AUDIENCE"
    GENERATING = "GENERATING"
    RESULT = "RESULT"


class Audience(str, Enum):
    """Целевая аудитория объяснения (бизнес-ТЗ §4)."""

    GRANDMA = "GRANDMA"   # для бабушки
    FRIENDS = "FRIENDS"   # для друзей
    CHILD = "CHILD"       # для ребёнка
    SOCIAL = "SOCIAL"     # для соцсетей


class Tone(str, Enum):
    """Тональности текста (бизнес-ТЗ §5)."""

    HUMOR = "HUMOR"           # юмористический
    RESPECTFUL = "RESPECTFUL" # уважительный
    WARM = "WARM"             # тёплый
    MEME = "MEME"             # мемный
    NEUTRAL = "NEUTRAL"       # нейтральный


class CardType(str, Enum):
    """Тип карточки (бизнес-ТЗ §6, ТЗ §9.4)."""

    PERSONAL = "personal"  # для пересылки близким — тёплая, спокойная
    SOCIAL = "social"      # для соцсетей — яркая, мемная


# Аудитория -> дефолтные тон и тип карточки.
AUDIENCE_DEFAULTS: dict[Audience, tuple[Tone, CardType]] = {
    Audience.GRANDMA: (Tone.WARM, CardType.PERSONAL),
    Audience.FRIENDS: (Tone.HUMOR, CardType.PERSONAL),
    Audience.CHILD: (Tone.WARM, CardType.PERSONAL),
    Audience.SOCIAL: (Tone.MEME, CardType.SOCIAL),
}

"""Промпт-движок (ТЗ §8.3): системный промпт на тональность + сборка user-промпта.

Системные промпты — версионируемые артефакты в каталоге prompts/{tone}.md.
Если файла нет, используется встроенный дефолт (чтобы система работала «из коробки»).
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from app.domain.enums import Audience, Tone
from app.domain.models import GenRequest
from app.generation.validator import FINAL_LINE_PREFIX, HASHTAG, MAIN_PHRASE

PROMPTS_DIR = Path(__file__).resolve().parents[2] / "prompts"
PROMPT_VERSION = "v1"

AUDIENCE_LABELS: dict[Audience, str] = {
    Audience.GRANDMA: "бабушка (пожилой человек, далёкий от технологий)",
    Audience.FRIENDS: "друзья (свои, неформальное общение)",
    Audience.CHILD: "ребёнок (простыми словами, без сложных терминов)",
    Audience.SOCIAL: "аудитория соцсетей (широкая, любит мемы и репосты)",
}

TONE_LABELS: dict[Tone, str] = {
    Tone.HUMOR: "юмористический",
    Tone.RESPECTFUL: "уважительный",
    Tone.WARM: "тёплый",
    Tone.MEME: "мемный",
    Tone.NEUTRAL: "нейтральный",
}

# Общие требования к структуре (guardrails, бизнес-ТЗ §5).
_STRUCTURE_GUARD = f"""
Текст ОБЯЗАТЕЛЬНО должен содержать все элементы:
1. Простое объяснение профессии.
2. Узнаваемый стереотип о профессии.
3. Описание того, чем человек занимается на самом деле.
4. Отдельную финальную строку, начинающуюся со слов: «{FINAL_LINE_PREFIX} …».
5. Фразу «{MAIN_PHRASE}».
6. Хештег {HASHTAG} в конце.
Не используй markdown. Ответь только готовым текстом карточки, без пояснений.
""".strip()

_DEFAULT_SYSTEM = """
Ты — копирайтер Ростелекома. Пишешь короткую персональную карточку, которая
ярко и понятно объясняет профессию человека. Тон: {tone}.
Пиши живо, на русском, 4–7 коротких предложений.
""".strip()


@lru_cache(maxsize=32)
def load_system_prompt(tone: Tone) -> str:
    """Читает prompts/{tone}.md; при отсутствии — встроенный дефолт."""
    path = PROMPTS_DIR / f"{tone.value.lower()}.md"
    if path.exists():
        base = path.read_text(encoding="utf-8").strip()
    else:
        base = _DEFAULT_SYSTEM.format(tone=TONE_LABELS[tone])
    return f"{base}\n\n{_STRUCTURE_GUARD}"


def build_user_prompt(req: GenRequest, hint: str | None = None) -> str:
    """Собирает user-промпт из данных анкеты (+ подсказка при докрутке, ТЗ §8.4)."""
    parts = [
        f"Профессия: {req.profession}",
        f"Для кого объяснение: {AUDIENCE_LABELS[req.audience]}",
        f"Тональность: {TONE_LABELS[req.tone]}",
    ]
    if req.description:
        parts.append(f"Что рассказал о работе: {req.description}")
    if hint:
        parts.append(
            f"ВАЖНО: предыдущий вариант не прошёл проверку ({hint}). "
            f"Исправь и верни полный текст со всеми обязательными элементами."
        )
    return "\n".join(parts)

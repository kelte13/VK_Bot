"""Валидация вывода LLM на обязательные элементы (ТЗ §8.4, бизнес-ТЗ §5)."""
from __future__ import annotations

from dataclasses import dataclass

HASHTAG = "#ЯВлияю"
MAIN_PHRASE = "Ты влияешь на ход событий"
FINAL_LINE_PREFIX = "И поэтому ты влияешь на"
MIN_LENGTH = 120  # эвристика «содержательности» (объяснение+стереотип+суть)


@dataclass
class ValidationResult:
    ok: bool
    missing: list[str]

    def as_hint(self) -> str:
        """Подсказка для докрутки промпта (ТЗ §8.4)."""
        return "; ".join(self.missing)


def validate_text(text: str) -> ValidationResult:
    """Проверяет наличие обязательных элементов в сгенерированном тексте."""
    missing: list[str] = []
    norm = text.strip()
    lower = norm.lower()

    if HASHTAG.lower() not in lower:
        missing.append(f"нет хештега {HASHTAG}")
    if MAIN_PHRASE.lower() not in lower:
        missing.append(f"нет фразы «{MAIN_PHRASE}»")
    if FINAL_LINE_PREFIX.lower() not in lower:
        missing.append(f"нет финальной строки «{FINAL_LINE_PREFIX}…»")
    if len(norm) < MIN_LENGTH:
        missing.append("текст слишком короткий (нет объяснения/стереотипа/сути работы)")

    return ValidationResult(ok=not missing, missing=missing)

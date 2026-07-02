"""Оффлайн-генератор по шаблону (ТЗ §8.2, dev-режим без ключей API).

Не ходит в сеть. Генерирует валидный текст (проходит validator), варьируя по seed.
Профессию/тональность извлекает из user-промпта, собранного prompt_engine.
"""
from __future__ import annotations

import random
import re

from app.generation.validator import FINAL_LINE_PREFIX, HASHTAG, MAIN_PHRASE

_PROF_RE = re.compile(r"Профессия:\s*(.+)")
_TONE_RE = re.compile(r"Тональность:\s*(.+)")

# Заготовки «стереотип / реальная суть» в зависимости от тона.
_FLAVORS: dict[str, list[tuple[str, str]]] = {
    "юмористический": [
        ("Все думают, что {p} просто нажимает кнопки и пьёт кофе.",
         "На деле {p} держит на себе половину процессов и тушит пожары до того, как их заметят."),
    ],
    "мемный": [
        ("{P}? «Ну это как бы несложно» — говорят те, кто ни разу не пробовал.",
         "А {p} тем временем в одиночку вывозит то, что остальные боятся даже открыть."),
    ],
    "уважительный": [
        ("Про {p} часто думают, что это рутинная работа.",
         "Но именно {p} принимает решения, от которых зависят реальные люди и результат."),
    ],
    "тёплый": [
        ("Кто-то видит в профессии «{p}» просто должность.",
         "А на самом деле {p} каждый день делает чью-то жизнь чуть проще и надёжнее."),
    ],
    "нейтральный": [
        ("Профессия «{p}» кажется понятной со стороны.",
         "В реальности {p} решает задачи, которые незаметны снаружи, но важны для всех."),
    ],
}
_INTRO = "Если коротко: {p} — это человек, без которого многое просто не работает."


def _pick_flavor(tone_label: str) -> list[tuple[str, str]]:
    for key, val in _FLAVORS.items():
        if key in tone_label:
            return val
    return _FLAVORS["нейтральный"]


class StubGenerator:
    name = "stub"

    async def complete(self, system_prompt: str, user_prompt: str, *, seed: int | None = None) -> tuple[str, int]:
        prof_m = _PROF_RE.search(user_prompt)
        tone_m = _TONE_RE.search(user_prompt)
        prof = (prof_m.group(1).strip() if prof_m else "специалист").rstrip(".")
        tone_label = tone_m.group(1).strip().lower() if tone_m else "нейтральный"

        rnd = random.Random(seed)
        stereotype, reality = rnd.choice(_pick_flavor(tone_label))

        lines = [
            _INTRO.format(p=prof),
            stereotype.format(p=prof, P=prof.capitalize()),
            reality.format(p=prof, P=prof.capitalize()),
            f"{FINAL_LINE_PREFIX} то, каким становится каждый день вокруг тебя.",
            MAIN_PHRASE + ".",
            HASHTAG,
        ]
        text = "\n".join(lines)
        return text, len(text)

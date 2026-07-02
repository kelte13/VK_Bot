"""VK-клавиатуры: выбор аудитории и CTA после результата (ТЗ §6.5, §13)."""
from __future__ import annotations

import json

from app.domain.enums import Audience

_COLORS = {"primary": "primary", "secondary": "secondary", "positive": "positive"}


def _text_button(label: str, payload: dict, color: str = "secondary") -> dict:
    return {
        "action": {"type": "text", "label": label, "payload": json.dumps(payload, ensure_ascii=False)},
        "color": _COLORS.get(color, "secondary"),
    }


def _link_button(label: str, url: str) -> dict:
    return {"action": {"type": "open_link", "label": label, "link": url}}


def _kb(rows: list[list[dict]], inline: bool = False, one_time: bool = False) -> str:
    return json.dumps({"one_time": one_time, "inline": inline, "buttons": rows}, ensure_ascii=False)


def start() -> str:
    return _kb([[_text_button("Начать", {"cmd": "start"}, "primary")]], one_time=True)


def skip() -> str:
    return _kb([[_text_button("Пропустить", {"cmd": "skip"})]], one_time=True)


def audience() -> str:
    """Выбор целевой аудитории (бизнес-ТЗ §4)."""
    rows = [
        [_text_button("Для бабушки", {"cmd": "audience", "value": Audience.GRANDMA.value})],
        [_text_button("Для друзей", {"cmd": "audience", "value": Audience.FRIENDS.value})],
        [_text_button("Для ребёнка", {"cmd": "audience", "value": Audience.CHILD.value})],
        [_text_button("Для соцсетей", {"cmd": "audience", "value": Audience.SOCIAL.value})],
    ]
    return _kb(rows, one_time=True)


def result(map_url: str, vacancies_url: str) -> str:
    """CTA после карточки (ТЗ §13)."""
    rows = [
        [_text_button("🔁 Ещё вариант", {"cmd": "regen"}, "primary")],
        [_text_button("📤 Поделиться (#ЯВлияю)", {"cmd": "share"}, "positive")],
        [_link_button("🗺 Карта профессий", map_url)],
        [_link_button("💼 Вакансии Ростелекома", vacancies_url)],
        [_text_button("🔄 Заново", {"cmd": "restart"})],
    ]
    return _kb(rows)

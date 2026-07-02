"""Точка входа: запуск webhook-сервиса (ТЗ §7, §19).

Запуск:  python main.py
   либо: uvicorn app.ingress.app:app --reload
"""
from __future__ import annotations

import uvicorn

from app.config import get_settings


def main() -> None:
    settings = get_settings()
    uvicorn.run(
        "app.ingress.app:app",
        host="0.0.0.0",
        port=8000,
        log_level=settings.log_level.lower(),
    )


if __name__ == "__main__":
    main()

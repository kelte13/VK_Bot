"""Запуск бота в режиме Long Poll (реальный VK, без публичного URL).

Требуется VK_TOKEN в .env. Запуск:  python -m scripts.run_longpoll
"""
from __future__ import annotations

import asyncio

from app.config import get_settings
from app.container import Container
from app.logging_conf import configure_logging
from app.vk.longpoll import LongPollRunner


async def main() -> None:
    settings = get_settings()
    configure_logging(settings.log_level)
    container = Container(settings)
    try:
        await LongPollRunner(container).run()
    finally:
        await container.aclose()


if __name__ == "__main__":
    asyncio.run(main())

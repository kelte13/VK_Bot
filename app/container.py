"""Composition root: сборка всех слоёв из настроек (ТЗ §2, §4)."""
from __future__ import annotations

from app.config import Settings, get_settings
from app.dialog.handler import DialogHandler
from app.generation.service import build_generator
from app.rendering.card import CardRenderer
from app.storage.files import build_file_store
from app.storage.state_store import build_state_store
from app.vk.client import build_vk_client


class Container:
    """Держит собранные зависимости на время жизни приложения."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.store = build_state_store(self.settings.redis_url)
        self.files = build_file_store(self.settings)
        self.generator = build_generator(self.settings, self.store)
        self.renderer = CardRenderer()
        self.vk = build_vk_client(self.settings)
        self.handler = DialogHandler(
            settings=self.settings,
            store=self.store,
            files=self.files,
            generator=self.generator,
            renderer=self.renderer,
            vk=self.vk,
        )

    async def aclose(self) -> None:
        await self.store.close()

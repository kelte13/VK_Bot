"""Симуляция полного диалога без VK и сети (ТЗ §18.3).

Прогоняет сценарий как настоящую переписку и печатает реплики бота на каждом шаге,
сохраняет итоговую карточку. Позволяет проверить бота без токена VK.

Запуск:  python -m scripts.simulate
"""
from __future__ import annotations

import asyncio
import io
from pathlib import Path

from PIL import Image, ImageDraw

from app.config import Settings
from app.dialog.handler import DialogHandler
from app.domain.enums import Audience
from app.domain.models import IncomingMessage
from app.generation.service import build_generator
from app.rendering.card import CardRenderer
from app.storage.files import LocalFileStore
from app.storage.state_store import MemoryStateStore

PEER = 1001


def _photo() -> bytes:
    img = Image.new("RGB", (700, 700), (120, 150, 200))
    ImageDraw.Draw(img).ellipse([250, 220, 450, 420], fill=(240, 220, 200))
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue()


class PrintingVK:
    """Печатает реплики бота вместо отправки в VK; отдаёт фото при download."""

    def __init__(self) -> None:
        self.last_card: bytes | None = None

    async def send_message(self, peer_id, text, keyboard=None, attachment=None):
        print(f"\n🤖 БОТ → {text}")
        if keyboard:
            import json

            labels = [b[0]["action"]["label"] for b in json.loads(keyboard)["buttons"]]
            print(f"   [кнопки: {', '.join(labels)}]")
        if attachment:
            print(f"   [вложение: {attachment}]")

    async def download(self, url):
        return _photo()

    async def upload_photo(self, peer_id, image, filename="card.png"):
        self.last_card = image
        return "photo-1_100500"


async def main() -> None:
    settings = Settings(LLM_PROVIDER="stub", LLM_FALLBACK_PROVIDER="stub")
    store = MemoryStateStore()
    vk = PrintingVK()
    handler = DialogHandler(
        settings=settings,
        store=store,
        files=LocalFileStore("var/sim"),
        generator=build_generator(settings, store),
        renderer=CardRenderer(),
        vk=vk,
    )

    async def user(desc: str, **kw):
        print(f"\n👤 ПОЛЬЗОВАТЕЛЬ: {desc}")
        await handler.handle(IncomingMessage(peer_id=PEER, **kw))

    await user("нажал «Начать»", payload={"cmd": "start"})
    await user("прислал фото", photo_urls=["http://example/photo.jpg"])
    await user("написал «врач-кардиолог»", text="врач-кардиолог")
    await user("нажал «Пропустить»", payload={"cmd": "skip"})
    await user("выбрал «Для соцсетей»", payload={"cmd": "audience", "value": Audience.SOCIAL.value})
    await user("нажал «Ещё вариант»", payload={"cmd": "regen"})

    if vk.last_card:
        out = Path("var/sim/result.png")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(vk.last_card)
        print(f"\n✅ Итоговая карточка сохранена: {out}")


if __name__ == "__main__":
    asyncio.run(main())

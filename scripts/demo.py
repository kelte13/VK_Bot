"""Оффлайн-демо всего конвейера без VK/сети (ТЗ §18.3).

Создаёт синтетическое фото, генерирует текст (stub-LLM), собирает карточку кодом
и сохраняет PNG в var/demo/. Полезно для быстрой проверки rendering/generation.

Запуск:  python -m scripts.demo
"""
from __future__ import annotations

import asyncio
import io
from pathlib import Path

from PIL import Image, ImageDraw

from app.config import get_settings
from app.domain.enums import AUDIENCE_DEFAULTS, Audience
from app.domain.models import CardSpec, GenRequest
from app.generation.service import build_generator
from app.rendering.card import CardRenderer
from app.storage.state_store import MemoryStateStore


def _synthetic_photo() -> bytes:
    """Заглушка «фото пользователя» — градиент с кружком (лицо)."""
    img = Image.new("RGB", (800, 800), (120, 150, 200))
    d = ImageDraw.Draw(img)
    for y in range(800):
        d.line([(0, y), (800, y)], fill=(120, 150 - y // 12, 200 - y // 8))
    d.ellipse([300, 250, 500, 450], fill=(240, 220, 200))  # «лицо»
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue()


async def main() -> None:
    settings = get_settings()
    store = MemoryStateStore()
    generator = build_generator(settings, store)
    renderer = CardRenderer()
    photo = _synthetic_photo()

    out_dir = Path("var/demo")
    out_dir.mkdir(parents=True, exist_ok=True)

    for audience in Audience:
        tone, card_type = AUDIENCE_DEFAULTS[audience]
        req = GenRequest(
            profession="сетевой инженер",
            description="настраиваю оборудование и слежу, чтобы интернет работал",
            audience=audience,
            tone=tone,
        )
        gen = await generator.generate(req)
        print(f"\n=== {audience.value} / {tone.value} (model={gen.model}) ===")
        print(gen.variants[0])

        spec = CardSpec(
            card_type=card_type,
            text=gen.variants[0],
            photo_bytes=photo,
            qr_url=settings.professions_map_url,
            vacancies_url=settings.vacancies_url,
        )
        png = renderer.render(spec)
        path = out_dir / f"card_{audience.value.lower()}.png"
        path.write_bytes(png)
        print(f"-> {path} ({len(png)} bytes)")


if __name__ == "__main__":
    asyncio.run(main())

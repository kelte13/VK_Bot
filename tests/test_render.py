"""Тесты рендеринга карточки (ТЗ §9)."""
import io

import pytest
from PIL import Image

from app.domain.enums import CardType
from app.domain.models import CardSpec
from app.rendering.card import CardRenderer, RenderError

TEXT = (
    "Если коротко: врач — это человек, без которого никуда.\n"
    "Все думают, что он только рецепты выписывает.\n"
    "На деле он каждый день принимает решения, от которых зависят жизни.\n"
    "И поэтому ты влияешь на здоровье целого города.\n"
    "Ты влияешь на ход событий.\n#ЯВлияю"
)


@pytest.mark.parametrize("card_type", list(CardType))
def test_render_produces_png(photo_bytes, card_type):
    spec = CardSpec(
        card_type=card_type,
        text=TEXT,
        photo_bytes=photo_bytes,
        qr_url="https://rt.ru/map",
        vacancies_url="https://rt.ru/vacancies",
    )
    png = CardRenderer().render(spec)
    assert png[:8] == b"\x89PNG\r\n\x1a\n"  # сигнатура PNG
    img = Image.open(io.BytesIO(png))
    assert img.size == (1080, 1350)


def test_render_without_photo_raises():
    spec = CardSpec(
        card_type=CardType.PERSONAL,
        text=TEXT,
        photo_bytes=None,
        qr_url="https://rt.ru/map",
        vacancies_url="https://rt.ru/vacancies",
    )
    with pytest.raises(RenderError):
        CardRenderer().render(spec)

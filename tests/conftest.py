"""Общие фикстуры тестов."""
from __future__ import annotations

import io

import pytest
from PIL import Image


@pytest.fixture
def photo_bytes() -> bytes:
    """Валидное синтетическое фото (>= 400px)."""
    img = Image.new("RGB", (600, 600), (100, 140, 190))
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue()

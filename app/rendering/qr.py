"""Генерация QR-кода (ТЗ §9.6) на segno."""
from __future__ import annotations

import io

import segno
from PIL import Image


def make_qr(url: str, size: int, *, dark: str = "#101820", light: str = "#FFFFFF") -> Image.Image:
    """QR-код как RGBA Image размером size×size пикселей."""
    qr = segno.make(url, error="m")
    buf = io.BytesIO()
    # scale подбираем так, чтобы итог был >= size, затем ресайзим точно.
    qr.save(buf, kind="png", scale=10, dark=dark, light=light, border=2)
    buf.seek(0)
    img = Image.open(buf).convert("RGBA")
    return img.resize((size, size), Image.Resampling.NEAREST)

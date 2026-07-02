"""Обработка фото пользователя (ТЗ §10): валидация + техническая коррекция кодом.

Только Pillow (обязательная зависимость). Детекция лица (mediapipe/opencv) и удаление
фона (rembg) — опциональны и подключаются мягкими импортами (ТЗ §10.2–10.3).
"""
from __future__ import annotations

import io

from PIL import Image, ImageDraw, ImageEnhance, ImageOps

MIN_SIDE = 400
MAX_PIXELS = 40_000_000  # защита от «декомпресс-бомбы» (ТЗ §10.1)


class PhotoError(ValueError):
    """Фото не прошло валидацию (ТЗ §10.1)."""


def load_and_validate(data: bytes) -> Image.Image:
    """Проверяет формат/размер, нормализует ориентацию по EXIF (ТЗ §10.1–10.2)."""
    try:
        img = Image.open(io.BytesIO(data))
        img.verify()  # проверка целостности
        img = Image.open(io.BytesIO(data))  # verify() «расходует» файл — открываем заново
    except Exception as exc:  # noqa: BLE001 - любое повреждение = невалидно
        raise PhotoError("не удалось прочитать изображение") from exc

    if img.width * img.height > MAX_PIXELS:
        raise PhotoError("изображение слишком большое")
    if min(img.width, img.height) < MIN_SIDE:
        raise PhotoError(f"фото слишком маленькое (мин. сторона {MIN_SIDE}px)")

    img = ImageOps.exif_transpose(img)  # нормализация ориентации
    return img.convert("RGB")


def _rounded_mask(size: tuple[int, int], radius: int) -> Image.Image:
    mask = Image.new("L", size, 0)
    draw = ImageDraw.Draw(mask)
    draw.rounded_rectangle([(0, 0), (size[0] - 1, size[1] - 1)], radius=radius, fill=255)
    return mask


def fit_into(
    img: Image.Image,
    box: dict,
    *,
    enhance: bool = True,
) -> Image.Image:
    """Вписывает фото в зону layout: cover-кроп, скругление, мягкая цветокоррекция.

    box: {"w","h","radius"?,"fit"?} из layout.json (ТЗ §9.2).
    Возвращает RGBA размером (w,h) с прозрачными скруглёнными углами.
    """
    w, h = int(box["w"]), int(box["h"])
    radius = int(box.get("radius", 0))

    if box.get("fit", "cover") == "cover":
        fitted = ImageOps.fit(img, (w, h), method=Image.Resampling.LANCZOS, centering=(0.5, 0.4))
    else:  # contain
        fitted = img.copy()
        fitted.thumbnail((w, h), Image.Resampling.LANCZOS)
        canvas = Image.new("RGB", (w, h), (240, 240, 240))
        canvas.paste(fitted, ((w - fitted.width) // 2, (h - fitted.height) // 2))
        fitted = canvas

    if enhance:  # мягкая коррекция (ТЗ §10.2)
        fitted = ImageOps.autocontrast(fitted, cutoff=1)
        fitted = ImageEnhance.Color(fitted).enhance(1.05)

    rgba = fitted.convert("RGBA")
    if radius > 0:
        rgba.putalpha(_rounded_mask((w, h), radius))
    return rgba


def remove_background(img: Image.Image) -> Image.Image:
    """Опциональное удаление фона через rembg (ТЗ §10.3). Требует пакет rembg."""
    from rembg import remove  # опциональная зависимость

    return remove(img)

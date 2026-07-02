"""Сборка карточки кодом (ТЗ §9): фон + фото + текст + хештег + QR + ссылка.

Композиция управляется layout.json (координаты/стили зон отделены от кода, ТЗ §9.2).
Текст рендерится строго кодом — никакой генеративки (ТЗ §9.1).
"""
from __future__ import annotations

import io
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from app.domain.enums import CardType
from app.domain.models import CardSpec
from app.generation.validator import HASHTAG
from app.rendering import photo as photo_mod
from app.rendering.qr import make_qr

TEMPLATES_DIR = Path(__file__).resolve().parents[2] / "templates"

# Системные шрифты-фолбэки (если брендового нет) — с поддержкой кириллицы.
_FONT_FALLBACKS = ["arial.ttf", "segoeui.ttf", "DejaVuSans.ttf", "Verdana.ttf"]


class RenderError(RuntimeError):
    """Не удалось собрать карточку / отсутствует обязательный элемент (ТЗ §9.5)."""


def _load_layout(card_type: CardType) -> tuple[dict, Path]:
    layout_dir = TEMPLATES_DIR / card_type.value
    layout_path = layout_dir / "layout.json"
    if not layout_path.exists():
        raise RenderError(f"нет layout.json для {card_type.value}")
    return json.loads(layout_path.read_text(encoding="utf-8")), layout_dir


def _load_font(layout_dir: Path, name: str, size: int) -> ImageFont.FreeTypeFont:
    for candidate in [layout_dir / name, Path(name), *_FONT_FALLBACKS]:
        try:
            return ImageFont.truetype(str(candidate), size)
        except (OSError, ValueError):
            continue
    return ImageFont.load_default()  # крайний фолбэк (bitmap)


def _background(layout: dict, layout_dir: Path) -> Image.Image:
    size = tuple(layout["size"])
    bg_path = layout_dir / "background.png"
    if bg_path.exists():
        return Image.open(bg_path).convert("RGBA").resize(size)
    # синтетический фон, если брендового нет (работает «из коробки»)
    color = layout.get("bg_color", "#F4F1EC")
    return Image.new("RGBA", size, color)


def _wrap(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_w: int) -> list[str]:
    """Переносит текст по ширине с учётом существующих \\n (ТЗ §9.3)."""
    lines: list[str] = []
    for paragraph in text.split("\n"):
        if not paragraph.strip():
            lines.append("")
            continue
        words, cur = paragraph.split(" "), ""
        for word in words:
            trial = f"{cur} {word}".strip()
            if draw.textlength(trial, font=font) <= max_w or not cur:
                cur = trial
            else:
                lines.append(cur)
                cur = word
        if cur:
            lines.append(cur)
    return lines


def _fit_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    layout_dir: Path,
    box: dict,
) -> tuple[ImageFont.FreeTypeFont, list[str], int]:
    """Подбирает кегль так, чтобы текст влез в рамку (ТЗ §9.3)."""
    size = int(box["size"])
    gap = int(box.get("line_gap", 8))
    while size >= 14:
        font = _load_font(layout_dir, box.get("font", "arial.ttf"), size)
        lines = _wrap(draw, text, font, int(box["w"]))
        line_h = size + gap
        if line_h * len(lines) <= int(box["h"]):
            return font, lines, line_h
        size -= 2
    return font, lines, size + gap  # вернём как есть, если не влезло минимальным кеглем


def render_card(spec: CardSpec) -> bytes:
    """Собирает PNG-карточку и возвращает байты. Бросает RenderError при нехватке элементов."""
    if not spec.photo_bytes:
        raise RenderError("нет фото пользователя")
    if not spec.text.strip():
        raise RenderError("нет текста карточки")

    layout, layout_dir = _load_layout(spec.card_type)
    canvas = _background(layout, layout_dir)
    draw = ImageDraw.Draw(canvas)

    # --- фото ---
    src = photo_mod.load_and_validate(spec.photo_bytes)
    photo_zone = layout["photo"]
    fitted = photo_mod.fit_into(src, photo_zone)
    canvas.alpha_composite(fitted, (int(photo_zone["x"]), int(photo_zone["y"])))

    # --- текст (без строки хештега — она рисуется отдельно) ---
    body = "\n".join(
        ln for ln in spec.text.splitlines() if ln.strip().lower() != HASHTAG.lower()
    ).strip()
    text_zone = layout["text"]
    font, lines, line_h = _fit_text(draw, body, layout_dir, text_zone)
    y = int(text_zone["y"])
    for line in lines:
        draw.text((int(text_zone["x"]), y), line, font=font, fill=text_zone.get("color", "#101820"))
        y += line_h

    # --- хештег ---
    hz = layout["hashtag"]
    hfont = _load_font(layout_dir, hz.get("font", "arial.ttf"), int(hz["size"]))
    draw.text((int(hz["x"]), int(hz["y"])), spec.hashtag, font=hfont, fill=hz.get("color", "#FF6600"))

    # --- ссылка на вакансии (ТЗ §9.5) ---
    if "link" in layout:
        lz = layout["link"]
        lfont = _load_font(layout_dir, lz.get("font", "arial.ttf"), int(lz["size"]))
        draw.text((int(lz["x"]), int(lz["y"])), spec.vacancies_url, font=lfont, fill=lz.get("color", "#555555"))

    # --- QR на карту профессий (ТЗ §9.6) ---
    qz = layout["qr"]
    qr_img = make_qr(spec.qr_url, int(qz["w"]))
    canvas.alpha_composite(qr_img, (int(qz["x"]), int(qz["y"])))

    out = io.BytesIO()
    canvas.convert("RGB").save(out, format="PNG")
    return out.getvalue()


class CardRenderer:
    """Обёртка слоя рендеринга (ТЗ §4.4). Не знает о VK/LLM."""

    def render(self, spec: CardSpec) -> bytes:
        return render_card(spec)

"""Слой генерации текста (ТЗ §8)."""
from app.generation.base import GenerationError, TextGenerator
from app.generation.service import GenerationService, build_generator

__all__ = [
    "TextGenerator",
    "GenerationError",
    "GenerationService",
    "build_generator",
]

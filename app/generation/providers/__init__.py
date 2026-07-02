"""Провайдеры LLM (ТЗ §8.2)."""
from app.generation.providers.openai_like import OpenAILikeGenerator
from app.generation.providers.stub import StubGenerator
from app.generation.providers.yandex import YandexGPTGenerator

__all__ = ["StubGenerator", "OpenAILikeGenerator", "YandexGPTGenerator"]

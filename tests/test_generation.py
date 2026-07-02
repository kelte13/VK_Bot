"""Тесты слоя генерации: stub проходит валидацию, сервис отдаёт результат."""
import pytest

from app.config import Settings
from app.domain.enums import Tone
from app.domain.models import GenRequest
from app.domain.enums import Audience
from app.generation.service import build_generator
from app.generation.validator import validate_text
from app.storage.state_store import MemoryStateStore


@pytest.mark.parametrize("tone", list(Tone))
async def test_stub_output_is_valid(tone):
    settings = Settings(LLM_PROVIDER="stub", LLM_FALLBACK_PROVIDER="stub")
    gen = build_generator(settings, MemoryStateStore())
    req = GenRequest(profession="врач", audience=Audience.FRIENDS, tone=tone)
    res = await gen.generate(req)
    assert res.variants
    assert validate_text(res.variants[0]).ok


async def test_cache_returns_same_text():
    settings = Settings(LLM_PROVIDER="stub", LLM_FALLBACK_PROVIDER="stub")
    store = MemoryStateStore()
    gen = build_generator(settings, store)
    req = GenRequest(profession="пекарь", audience=Audience.GRANDMA, tone=Tone.WARM, seed=0)
    first = await gen.generate(req)
    second = await gen.generate(req)
    assert first.variants[0] == second.variants[0]
    assert second.model.endswith("cache")

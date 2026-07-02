"""Хранилище состояния диалога и служебных ключей (ТЗ §5.1, §7.3, §8.5, §11.1).

Две реализации:
- MemoryStateStore — для локальной разработки/тестов (без Redis);
- RedisStateStore — прод.

Ключи (ТЗ §11.1): fsm:{peer}, dedup:{event}, lock:gen:{peer}, rl:{peer}, cache:gen:{hash}.
"""
from __future__ import annotations

import abc
import time

from app.domain.models import DialogState

FSM_TTL = 24 * 3600
DEDUP_TTL = 3600
LOCK_TTL = 60
RL_WINDOW = 60


class StateStore(abc.ABC):
    """Абстракция состояния (ТЗ §4.6)."""

    # --- FSM ---
    @abc.abstractmethod
    async def load_state(self, peer_id: int) -> DialogState: ...

    @abc.abstractmethod
    async def save_state(self, state: DialogState) -> None: ...

    @abc.abstractmethod
    async def reset_state(self, peer_id: int) -> None: ...

    # --- Идемпотентность (ТЗ §7.3) ---
    @abc.abstractmethod
    async def seen_event(self, event_id: str) -> bool:
        """True, если событие уже обрабатывалось (и помечает как виденное)."""

    # --- Лок генерации (ТЗ §8.5) ---
    @abc.abstractmethod
    async def acquire_gen_lock(self, peer_id: int) -> bool: ...

    @abc.abstractmethod
    async def release_gen_lock(self, peer_id: int) -> None: ...

    # --- Rate limiting (ТЗ §7.4) ---
    @abc.abstractmethod
    async def hit_rate_limit(self, peer_id: int, limit: int) -> bool:
        """True, если лимит превышен."""

    # --- Кэш генерации (ТЗ §8.5) ---
    @abc.abstractmethod
    async def cache_get(self, key: str) -> str | None: ...

    @abc.abstractmethod
    async def cache_set(self, key: str, value: str, ttl: int) -> None: ...

    async def close(self) -> None:  # pragma: no cover - переопределяется по надобности
        return None


class MemoryStateStore(StateStore):
    """In-memory реализация с эмуляцией TTL (для разработки/тестов)."""

    def __init__(self) -> None:
        self._data: dict[str, tuple[str, float | None]] = {}
        self._counters: dict[str, list[float]] = {}

    def _get(self, key: str) -> str | None:
        item = self._data.get(key)
        if item is None:
            return None
        value, expires = item
        if expires is not None and expires < time.time():
            self._data.pop(key, None)
            return None
        return value

    def _set(self, key: str, value: str, ttl: int | None = None) -> None:
        expires = time.time() + ttl if ttl else None
        self._data[key] = (value, expires)

    async def load_state(self, peer_id: int) -> DialogState:
        raw = self._get(f"fsm:{peer_id}")
        if raw is None:
            return DialogState(peer_id=peer_id)
        return DialogState.model_validate_json(raw)

    async def save_state(self, state: DialogState) -> None:
        state.touch()
        self._set(f"fsm:{state.peer_id}", state.model_dump_json(), FSM_TTL)

    async def reset_state(self, peer_id: int) -> None:
        self._data.pop(f"fsm:{peer_id}", None)

    async def seen_event(self, event_id: str) -> bool:
        key = f"dedup:{event_id}"
        if self._get(key) is not None:
            return True
        self._set(key, "1", DEDUP_TTL)
        return False

    async def acquire_gen_lock(self, peer_id: int) -> bool:
        key = f"lock:gen:{peer_id}"
        if self._get(key) is not None:
            return False
        self._set(key, "1", LOCK_TTL)
        return True

    async def release_gen_lock(self, peer_id: int) -> None:
        self._data.pop(f"lock:gen:{peer_id}", None)

    async def hit_rate_limit(self, peer_id: int, limit: int) -> bool:
        now = time.time()
        bucket = [t for t in self._counters.get(str(peer_id), []) if t > now - RL_WINDOW]
        if len(bucket) >= limit:
            self._counters[str(peer_id)] = bucket
            return True
        bucket.append(now)
        self._counters[str(peer_id)] = bucket
        return False

    async def cache_get(self, key: str) -> str | None:
        return self._get(key)

    async def cache_set(self, key: str, value: str, ttl: int) -> None:
        self._set(key, value, ttl)


class RedisStateStore(StateStore):
    """Redis-реализация (прод)."""

    def __init__(self, url: str) -> None:
        import redis.asyncio as aioredis  # локальный импорт: redis нужен только тут

        self._r = aioredis.from_url(url, encoding="utf-8", decode_responses=True)

    async def load_state(self, peer_id: int) -> DialogState:
        raw = await self._r.get(f"fsm:{peer_id}")
        if raw is None:
            return DialogState(peer_id=peer_id)
        return DialogState.model_validate_json(raw)

    async def save_state(self, state: DialogState) -> None:
        state.touch()
        await self._r.set(f"fsm:{state.peer_id}", state.model_dump_json(), ex=FSM_TTL)

    async def reset_state(self, peer_id: int) -> None:
        await self._r.delete(f"fsm:{peer_id}")

    async def seen_event(self, event_id: str) -> bool:
        # SET NX: True если ключа не было -> значит НЕ виден ранее.
        was_set = await self._r.set(f"dedup:{event_id}", "1", nx=True, ex=DEDUP_TTL)
        return not bool(was_set)

    async def acquire_gen_lock(self, peer_id: int) -> bool:
        return bool(
            await self._r.set(f"lock:gen:{peer_id}", "1", nx=True, ex=LOCK_TTL)
        )

    async def release_gen_lock(self, peer_id: int) -> None:
        await self._r.delete(f"lock:gen:{peer_id}")

    async def hit_rate_limit(self, peer_id: int, limit: int) -> bool:
        key = f"rl:{peer_id}"
        count = await self._r.incr(key)
        if count == 1:
            await self._r.expire(key, RL_WINDOW)
        return count > limit

    async def cache_get(self, key: str) -> str | None:
        return await self._r.get(key)

    async def cache_set(self, key: str, value: str, ttl: int) -> None:
        await self._r.set(key, value, ex=ttl)

    async def close(self) -> None:
        await self._r.aclose()


def build_state_store(redis_url: str | None) -> StateStore:
    """Фабрика: Redis если задан URL, иначе in-memory."""
    if redis_url:
        return RedisStateStore(redis_url)
    return MemoryStateStore()

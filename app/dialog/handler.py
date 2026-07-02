"""FSM-обработчик диалога (ТЗ §6). Связывает storage / generation / rendering / vk.

Правило слоёв (ТЗ §4): здесь оркестрация; детали LLM/рендера/VK скрыты за сервисами.
"""
from __future__ import annotations

import asyncio
import uuid

from app.config import Settings
from app.domain.enums import AUDIENCE_DEFAULTS, Audience, State
from app.domain.models import CardSpec, DialogState, GenRequest, IncomingMessage
from app.dialog import messages as M
from app.generation.base import GenerationError
from app.generation.service import GenerationService
from app.logging_conf import get_logger, hash_peer
from app.rendering.card import CardRenderer, RenderError
from app.rendering.photo import PhotoError, load_and_validate
from app.storage.files import FileStore
from app.storage.state_store import StateStore
from app.vk import keyboards
from app.vk.client import VKClient

log = get_logger("dialog")


class DialogHandler:
    def __init__(
        self,
        settings: Settings,
        store: StateStore,
        files: FileStore,
        generator: GenerationService,
        renderer: CardRenderer,
        vk: VKClient,
    ) -> None:
        self._s = settings
        self._store = store
        self._files = files
        self._gen = generator
        self._renderer = renderer
        self._vk = vk

    # ---------------------------------------------------------------- вход
    async def handle(self, msg: IncomingMessage) -> None:
        """Точка входа: маршрутизация по состоянию/команде (ТЗ §6)."""
        cmd = (msg.payload or {}).get("cmd")
        state = await self._store.load_state(msg.peer_id)
        log.info("handle", peer=hash_peer(msg.peer_id), state=state.state, cmd=cmd)

        # Глобальные команды.
        if cmd in {"start", "restart"} or (state.state == State.START and not cmd):
            return await self._begin(state)
        if cmd == "regen":
            return await self._regenerate(state)
        if cmd == "share":
            return await self._vk.send_message(msg.peer_id, M.SHARE_HINT)

        dispatch = {
            State.WAIT_PHOTO: self._on_photo,
            State.WAIT_PROFESSION: self._on_profession,
            State.WAIT_DESCRIPTION: self._on_description,
            State.WAIT_AUDIENCE: self._on_audience,
            State.GENERATING: self._on_busy,
            State.RESULT: self._on_result_idle,
        }
        handler = dispatch.get(state.state, self._begin)
        await handler(state, msg)

    # ---------------------------------------------------------------- шаги
    async def _begin(self, state: DialogState, msg: IncomingMessage | None = None) -> None:
        await self._store.reset_state(state.peer_id)
        fresh = DialogState(peer_id=state.peer_id, state=State.WAIT_PHOTO)
        await self._store.save_state(fresh)
        await self._vk.send_message(state.peer_id, M.GREETING)

    async def _on_photo(self, state: DialogState, msg: IncomingMessage) -> None:
        if not msg.photo_urls:
            return await self._vk.send_message(state.peer_id, M.ASK_PHOTO_AGAIN)
        data = await self._vk.download(msg.photo_urls[-1])  # наибольший размер
        try:
            load_and_validate(data)  # валидация (ТЗ §10.1)
        except PhotoError as exc:
            return await self._vk.send_message(state.peer_id, f"{M.ASK_PHOTO_AGAIN}\n({exc})")
        key = f"photos/{state.peer_id}/{uuid.uuid4().hex}.jpg"
        await self._files.put(key, data, "image/jpeg")
        state.photo_ref = key
        state.state = State.WAIT_PROFESSION
        await self._store.save_state(state)
        await self._vk.send_message(state.peer_id, M.ASK_PROFESSION)

    async def _on_profession(self, state: DialogState, msg: IncomingMessage) -> None:
        prof = msg.text.strip()
        if len(prof) < 2:  # слишком короткий/неинформативный (ТЗ §6.3)
            return await self._vk.send_message(state.peer_id, M.PROFESSION_TOO_SHORT)
        state.profession = prof
        state.state = State.WAIT_DESCRIPTION
        await self._store.save_state(state)
        await self._vk.send_message(state.peer_id, M.ASK_DESCRIPTION, keyboard=keyboards.skip())

    async def _on_description(self, state: DialogState, msg: IncomingMessage) -> None:
        cmd = (msg.payload or {}).get("cmd")
        state.description = None if cmd == "skip" else (msg.text.strip() or None)
        state.state = State.WAIT_AUDIENCE
        await self._store.save_state(state)
        await self._vk.send_message(state.peer_id, M.ASK_AUDIENCE, keyboard=keyboards.audience())

    async def _on_audience(self, state: DialogState, msg: IncomingMessage) -> None:
        value = (msg.payload or {}).get("value")
        try:
            state.audience = Audience(value)
        except ValueError:
            return await self._vk.send_message(state.peer_id, M.ASK_AUDIENCE, keyboard=keyboards.audience())
        await self._store.save_state(state)
        await self._produce(state)

    async def _on_busy(self, state: DialogState, msg: IncomingMessage) -> None:
        await self._vk.send_message(state.peer_id, M.BUSY)

    async def _on_result_idle(self, state: DialogState, msg: IncomingMessage) -> None:
        # Любой свободный ввод на экране результата — подскажем действия.
        await self._vk.send_message(
            state.peer_id, M.RESULT_CAPTION,
            keyboard=keyboards.result(self._s.professions_map_url, self._s.vacancies_url),
        )

    async def _regenerate(self, state: DialogState) -> None:
        if state.audience is None or state.profession is None:
            return await self._begin(state)
        await self._produce(state, regen=True)

    # ------------------------------------------------- генерация + рендер
    async def _produce(self, state: DialogState, regen: bool = False) -> None:
        peer = state.peer_id
        if await self._store.hit_rate_limit(peer, self._s.rate_limit_per_minute):
            return await self._vk.send_message(peer, M.RATE_LIMITED)
        if not await self._store.acquire_gen_lock(peer):  # уже идёт генерация (ТЗ §8.5)
            return await self._vk.send_message(peer, M.BUSY)

        state.state = State.GENERATING
        await self._store.save_state(state)
        await self._vk.send_message(peer, M.GENERATING)

        try:
            tone, card_type = AUDIENCE_DEFAULTS[state.audience]
            state.variants_shown += 1
            req = GenRequest(
                profession=state.profession,
                description=state.description,
                audience=state.audience,
                tone=tone,
                seed=state.variants_shown if regen else 0,
            )
            gen = await self._gen.generate(req)
            photo_bytes = await self._files.get(state.photo_ref)
            spec = CardSpec(
                card_type=card_type,
                text=gen.variants[0],
                photo_bytes=photo_bytes,
                qr_url=self._s.professions_map_url,
                vacancies_url=self._s.vacancies_url,
            )
            # CPU-тяжёлый рендер — в отдельном потоке (ТЗ §17.1).
            png = await asyncio.to_thread(self._renderer.render, spec)

            gen_id = uuid.uuid4().hex
            card_key = f"cards/{peer}/{gen_id}.png"
            await self._files.put(card_key, png, "image/png")
            attachment = await self._vk.upload_photo(peer, png)

            state.last_generation_id = gen_id
            state.state = State.RESULT
            await self._store.save_state(state)
            await self._vk.send_message(
                peer, M.RESULT_CAPTION,
                keyboard=keyboards.result(self._s.professions_map_url, self._s.vacancies_url),
                attachment=attachment or None,
            )
            log.info("card_ready", peer=hash_peer(peer), gen_id=gen_id, model=gen.model)
        except (GenerationError, RenderError, PhotoError) as exc:
            log.warning("produce_failed", peer=hash_peer(peer), error=str(exc))
            state.state = State.RESULT
            await self._store.save_state(state)
            await self._vk.send_message(
                peer, M.GEN_ERROR,
                keyboard=keyboards.result(self._s.professions_map_url, self._s.vacancies_url),
            )
        finally:
            await self._store.release_gen_lock(peer)

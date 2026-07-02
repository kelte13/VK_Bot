"""Bots Long Poll режим (альтернатива Callback API, ТЗ §7).

Для локального теста в реальном VK: не нужен публичный HTTPS/ngrok, хватает токена.
Бот сам опрашивает сервер VK и передаёт события тому же DialogHandler.
"""
from __future__ import annotations

import asyncio

import httpx

from app.container import Container
from app.ingress.parser import parse_message_event, parse_message_new
from app.logging_conf import get_logger

log = get_logger("longpoll")


class LongPollRunner:
    def __init__(self, container: Container) -> None:
        self._c = container
        self._vk = container.vk

    async def _resolve_group_id(self) -> int:
        resp = await self._vk.api("groups.getById")
        # v5.199 -> {"groups": [...]}, старые версии -> [ ... ]
        groups = resp["groups"] if isinstance(resp, dict) else resp
        return int(groups[0]["id"])

    async def run(self) -> None:
        if self._vk._console:  # без токена Long Poll невозможен
            raise RuntimeError("VK_TOKEN не задан — Long Poll недоступен")

        group_id = await self._resolve_group_id()
        # Включаем Long Poll и нужные события (идемпотентно).
        await self._vk.api(
            "groups.setLongPollSettings",
            group_id=group_id,
            enabled=1,
            api_version=self._vk._v,
            message_new=1,
            message_event=1,
        )
        server = await self._vk.api("groups.getLongPollServer", group_id=group_id)
        key, srv, ts = server["key"], server["server"], server["ts"]
        log.info("longpoll_started", group_id=group_id)
        print(f"✅ Long Poll запущен для сообщества {group_id}. Напиши боту в VK.\n")

        async with httpx.AsyncClient(timeout=30) as client:
            while True:
                try:
                    r = await client.get(
                        srv, params={"act": "a_check", "key": key, "ts": ts, "wait": 25}
                    )
                    data = r.json()
                except httpx.HTTPError as exc:
                    log.warning("longpoll_http_error", error=str(exc))
                    await asyncio.sleep(2)
                    continue

                if "failed" in data:
                    failed = data["failed"]
                    if failed == 1:  # устарел ts
                        ts = data["ts"]
                    else:  # 2/3 — переполучить сервер/ключ
                        server = await self._vk.api("groups.getLongPollServer", group_id=group_id)
                        key, srv, ts = server["key"], server["server"], server["ts"]
                    continue

                ts = data["ts"]
                for update in data.get("updates", []):
                    asyncio.create_task(self._dispatch(update))

    async def _dispatch(self, update: dict) -> None:
        kind = update.get("type")
        try:
            if kind == "message_new":
                msg = parse_message_new(update)
            elif kind == "message_event":
                msg = parse_message_event(update)
            else:
                return
            await self._c.handler.handle(msg)
        except Exception:  # noqa: BLE001 - логируем, воркер не роняем
            log.exception("dispatch_error", kind=kind)

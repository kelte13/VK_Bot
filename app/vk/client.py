"""VK API клиент (ТЗ §12.2). Async, с деградацией в консоль без токена (dev-режим).

Методы:
- send_message: сообщение + клавиатура + вложение;
- download: скачать фото пользователя по URL;
- upload_photo: выгрузить готовую карточку и получить attachment-строку.
"""
from __future__ import annotations

import random

import httpx

from app.logging_conf import get_logger

log = get_logger("vk")

_API = "https://api.vk.com/method"


class VKClient:
    def __init__(self, token: str, api_version: str = "5.199", timeout: float = 20.0) -> None:
        self._token = token
        self._v = api_version
        self._timeout = timeout
        self._console = not bool(token)  # без токена — dev-режим (лог в консоль)

    async def _call(self, method: str, **params) -> dict:
        params.update({"access_token": self._token, "v": self._v})
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            resp = await client.post(f"{_API}/{method}", data=params)
            resp.raise_for_status()
            data = resp.json()
        if "error" in data:
            raise RuntimeError(f"VK API error: {data['error']}")
        return data["response"]

    async def api(self, method: str, **params) -> dict:
        """Публичный вызов произвольного метода VK API (нужен Long Poll)."""
        return await self._call(method, **params)

    async def send_message(
        self,
        peer_id: int,
        text: str,
        keyboard: str | None = None,
        attachment: str | None = None,
    ) -> None:
        if self._console:
            log.info("vk_send(console)", peer_id=peer_id, text=text, attachment=attachment)
            return
        await self._call(
            "messages.send",
            peer_id=peer_id,
            message=text,
            random_id=random.randint(1, 2**31),
            keyboard=keyboard or "",
            attachment=attachment or "",
        )

    async def download(self, url: str) -> bytes:
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            resp = await client.get(url)
            resp.raise_for_status()
            return resp.content

    async def upload_photo(self, peer_id: int, image: bytes, filename: str = "card.png") -> str:
        """Выгружает карточку в диалог и возвращает attachment 'photo{owner}_{id}' (ТЗ §12.2)."""
        if self._console:
            log.info("vk_upload(console)", peer_id=peer_id, size=len(image))
            return ""
        server = await self._call("photos.getMessagesUploadServer", peer_id=peer_id)
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            files = {"photo": (filename, image, "image/png")}
            up = await client.post(server["upload_url"], files=files)
            up.raise_for_status()
            up_data = up.json()
        saved = await self._call(
            "photos.saveMessagesPhoto",
            photo=up_data["photo"],
            server=up_data["server"],
            hash=up_data["hash"],
        )
        item = saved[0]
        return f"photo{item['owner_id']}_{item['id']}"


def build_vk_client(settings) -> VKClient:
    return VKClient(token=settings.vk_token, api_version=settings.vk_api_version)

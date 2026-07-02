"""FastAPI-приложение: webhook VK Callback (ТЗ §7)."""
from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.responses import PlainTextResponse

from app.config import get_settings
from app.container import Container
from app.ingress.parser import parse_message_event, parse_message_new
from app.logging_conf import configure_logging, get_logger

log = get_logger("ingress")


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    configure_logging(settings.log_level)
    if settings.sentry_dsn:  # ТЗ §15.2
        try:
            import sentry_sdk

            sentry_sdk.init(dsn=settings.sentry_dsn, traces_sample_rate=0.1)
        except ImportError:
            log.warning("sentry_sdk_not_installed")
    app.state.container = Container(settings)
    log.info(
        "startup",
        provider=settings.llm_provider,
        redis=settings.use_redis,
        s3=settings.use_s3,
        vk_console=not bool(settings.vk_token),
    )
    yield
    await app.state.container.aclose()


app = FastAPI(title="RT VK Card Bot", lifespan=lifespan)


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


async def _process(container: Container, body: dict, kind: str) -> None:
    """Фоновая обработка события (ТЗ §7.1 — не блокируем ответ VK)."""
    try:
        msg = parse_message_new(body) if kind == "message_new" else parse_message_event(body)
        await container.handler.handle(msg)
    except Exception:  # noqa: BLE001 - логируем и не роняем воркер
        log.exception("process_error", kind=kind)


@app.post("/vk/callback")
async def vk_callback(request: Request) -> Response:
    container: Container = request.app.state.container
    settings = container.settings
    body = await request.json()
    kind = body.get("type")

    # 1) Подтверждение сервера (ТЗ §7.1).
    if kind == "confirmation":
        return PlainTextResponse(settings.vk_confirm)

    # 2) Проверка secret (ТЗ §7.1, §16.3).
    if settings.vk_secret and body.get("secret") != settings.vk_secret:
        return PlainTextResponse("forbidden", status_code=403)

    # 3) Идемпотентность (ТЗ §7.3).
    event_id = body.get("event_id")
    if event_id and await container.store.seen_event(event_id):
        return PlainTextResponse("ok")

    # 4) Фоновая обработка поддерживаемых событий (ТЗ §7.2), мгновенный ACK.
    if kind in {"message_new", "message_event"}:
        asyncio.create_task(_process(container, body, kind))

    return PlainTextResponse("ok")

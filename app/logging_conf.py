"""Структурное JSON-логирование (ТЗ §15) на structlog."""
from __future__ import annotations

import hashlib
import logging

import structlog


def configure_logging(level: str = "INFO") -> None:
    logging.basicConfig(format="%(message)s", level=getattr(logging, level, logging.INFO))
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.JSONRenderer(ensure_ascii=False),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(
            getattr(logging, level, logging.INFO)
        ),
        cache_logger_on_first_use=True,
    )


def get_logger(name: str | None = None) -> structlog.stdlib.BoundLogger:
    return structlog.get_logger(name)


def hash_peer(peer_id: int | str) -> str:
    """Хеш идентификатора пользователя для логов (ТЗ §16.2 — не логируем сырые id)."""
    return hashlib.sha256(str(peer_id).encode()).hexdigest()[:12]

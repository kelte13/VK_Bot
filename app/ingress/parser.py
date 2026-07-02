"""Разбор событий VK Callback в доменный IncomingMessage (ТЗ §7.2)."""
from __future__ import annotations

from app.domain.models import IncomingMessage


def _largest_photo(attachments: list[dict]) -> list[str]:
    urls: list[str] = []
    for att in attachments or []:
        if att.get("type") != "photo":
            continue
        sizes = att.get("photo", {}).get("sizes", [])
        if sizes:
            best = max(sizes, key=lambda s: s.get("width", 0) * s.get("height", 0))
            urls.append(best["url"])
    return urls


def parse_message_new(body: dict) -> IncomingMessage:
    msg = body["object"]["message"]
    payload = msg.get("payload")
    if isinstance(payload, str):
        import json

        try:
            payload = json.loads(payload)
        except (ValueError, TypeError):
            payload = None
    return IncomingMessage(
        event_id=body.get("event_id"),
        peer_id=msg["peer_id"],
        text=msg.get("text", ""),
        photo_urls=_largest_photo(msg.get("attachments", [])),
        payload=payload if isinstance(payload, dict) else None,
    )


def parse_message_event(body: dict) -> IncomingMessage:
    obj = body["object"]
    payload = obj.get("payload")
    if isinstance(payload, str):
        import json

        try:
            payload = json.loads(payload)
        except (ValueError, TypeError):
            payload = None
    return IncomingMessage(
        event_id=body.get("event_id"),
        peer_id=obj["peer_id"],
        text="",
        payload=payload if isinstance(payload, dict) else None,
    )

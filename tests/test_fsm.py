"""Интеграционный тест FSM-сценария с фейковым VK и stub-LLM (ТЗ §18.3)."""
import io

from PIL import Image

from app.config import Settings
from app.dialog.handler import DialogHandler
from app.domain.enums import Audience, State
from app.domain.models import IncomingMessage
from app.generation.service import build_generator
from app.rendering.card import CardRenderer
from app.storage.files import LocalFileStore
from app.storage.state_store import MemoryStateStore


def _photo() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (600, 600), (100, 140, 190)).save(buf, format="JPEG")
    return buf.getvalue()


class FakeVK:
    def __init__(self) -> None:
        self.sent: list[dict] = []
        self.uploads = 0

    async def send_message(self, peer_id, text, keyboard=None, attachment=None):
        self.sent.append({"text": text, "keyboard": keyboard, "attachment": attachment})

    async def download(self, url):
        return _photo()

    async def upload_photo(self, peer_id, image, filename="card.png"):
        self.uploads += 1
        return "photo1_1"


def _build(tmp_path):
    settings = Settings(LLM_PROVIDER="stub", LLM_FALLBACK_PROVIDER="stub")
    store = MemoryStateStore()
    files = LocalFileStore(str(tmp_path))
    vk = FakeVK()
    handler = DialogHandler(
        settings=settings,
        store=store,
        files=files,
        generator=build_generator(settings, store),
        renderer=CardRenderer(),
        vk=vk,
    )
    return handler, store, vk


async def test_full_scenario_produces_card(tmp_path):
    handler, store, vk = _build(tmp_path)
    peer = 42

    await handler.handle(IncomingMessage(peer_id=peer, payload={"cmd": "start"}))
    assert (await store.load_state(peer)).state == State.WAIT_PHOTO

    await handler.handle(IncomingMessage(peer_id=peer, photo_urls=["http://x/photo.jpg"]))
    assert (await store.load_state(peer)).state == State.WAIT_PROFESSION

    await handler.handle(IncomingMessage(peer_id=peer, text="врач"))
    assert (await store.load_state(peer)).state == State.WAIT_DESCRIPTION

    await handler.handle(IncomingMessage(peer_id=peer, payload={"cmd": "skip"}))
    assert (await store.load_state(peer)).state == State.WAIT_AUDIENCE

    await handler.handle(
        IncomingMessage(peer_id=peer, payload={"cmd": "audience", "value": Audience.SOCIAL.value})
    )
    state = await store.load_state(peer)
    assert state.state == State.RESULT
    assert vk.uploads == 1
    assert vk.sent[-1]["attachment"] == "photo1_1"
    assert vk.sent[-1]["keyboard"] is not None


async def test_photo_required_before_profession(tmp_path):
    handler, store, vk = _build(tmp_path)
    peer = 7
    await handler.handle(IncomingMessage(peer_id=peer, payload={"cmd": "start"}))
    # шлём текст вместо фото — состояние не должно продвинуться
    await handler.handle(IncomingMessage(peer_id=peer, text="привет"))
    assert (await store.load_state(peer)).state == State.WAIT_PHOTO


async def test_regenerate_after_result(tmp_path):
    handler, store, vk = _build(tmp_path)
    peer = 99
    await handler.handle(IncomingMessage(peer_id=peer, payload={"cmd": "start"}))
    await handler.handle(IncomingMessage(peer_id=peer, photo_urls=["http://x/p.jpg"]))
    await handler.handle(IncomingMessage(peer_id=peer, text="пекарь"))
    await handler.handle(IncomingMessage(peer_id=peer, payload={"cmd": "skip"}))
    await handler.handle(
        IncomingMessage(peer_id=peer, payload={"cmd": "audience", "value": Audience.FRIENDS.value})
    )
    uploads_before = vk.uploads
    await handler.handle(IncomingMessage(peer_id=peer, payload={"cmd": "regen"}))
    assert vk.uploads == uploads_before + 1
    assert (await store.load_state(peer)).state == State.RESULT

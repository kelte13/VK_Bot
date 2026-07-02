"""Взаимодействие с VK API (ТЗ §4.5, §12.2)."""
from app.vk.client import VKClient, build_vk_client
from app.vk import keyboards

__all__ = ["VKClient", "build_vk_client", "keyboards"]

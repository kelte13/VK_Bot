"""Хранилище файлов: локальная папка или S3/Object Storage (ТЗ §11.2, §16).

Для локальной разработки используется LocalFileStore (папка ./var/storage).
S3 подключается опционально (boto3) — см. build_file_store.
"""
from __future__ import annotations

import abc
from pathlib import Path


class FileStore(abc.ABC):
    """Абстракция файлового хранилища."""

    @abc.abstractmethod
    async def put(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> str:
        """Сохранить и вернуть ссылку/ключ."""

    @abc.abstractmethod
    async def get(self, key: str) -> bytes: ...

    @abc.abstractmethod
    async def delete(self, key: str) -> None: ...


class LocalFileStore(FileStore):
    """Файлы на диске (для разработки)."""

    def __init__(self, base_dir: str) -> None:
        self._base = Path(base_dir)
        self._base.mkdir(parents=True, exist_ok=True)

    def _path(self, key: str) -> Path:
        p = self._base / key
        p.parent.mkdir(parents=True, exist_ok=True)
        return p

    async def put(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> str:
        self._path(key).write_bytes(data)
        return key

    async def get(self, key: str) -> bytes:
        return self._path(key).read_bytes()

    async def delete(self, key: str) -> None:
        self._path(key).unlink(missing_ok=True)


class S3FileStore(FileStore):
    """S3-совместимое хранилище / Yandex Object Storage (прод).

    Требует boto3 (опциональная зависимость). Вызовы вынесены в поток,
    чтобы не блокировать event loop (ТЗ §17.1).
    """

    def __init__(
        self,
        endpoint: str,
        bucket: str,
        access_key: str,
        secret_key: str,
        region: str = "ru-central1",
    ) -> None:
        import boto3  # опциональная зависимость

        self._bucket = bucket
        self._client = boto3.client(
            "s3",
            endpoint_url=endpoint,
            aws_access_key_id=access_key,
            aws_secret_access_key=secret_key,
            region_name=region,
        )

    async def put(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> str:
        import asyncio

        await asyncio.to_thread(
            self._client.put_object,
            Bucket=self._bucket,
            Key=key,
            Body=data,
            ContentType=content_type,
        )
        return key

    async def get(self, key: str) -> bytes:
        import asyncio

        obj = await asyncio.to_thread(
            self._client.get_object, Bucket=self._bucket, Key=key
        )
        return obj["Body"].read()

    async def delete(self, key: str) -> None:
        import asyncio

        await asyncio.to_thread(
            self._client.delete_object, Bucket=self._bucket, Key=key
        )


def build_file_store(settings) -> FileStore:
    """Фабрика: S3 если настроен, иначе локальная папка."""
    if settings.use_s3:
        return S3FileStore(
            endpoint=settings.s3_endpoint,
            bucket=settings.s3_bucket,
            access_key=settings.s3_access_key,
            secret_key=settings.s3_secret_key,
            region=settings.s3_region,
        )
    return LocalFileStore(settings.local_storage_dir)

"""Конфигурация из окружения (ТЗ §14). Все секреты — только из env."""
from __future__ import annotations

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    # --- VK ---
    vk_token: str = Field(default="", alias="VK_TOKEN")
    vk_secret: str = Field(default="", alias="VK_SECRET")
    vk_confirm: str = Field(default="", alias="VK_CONFIRM")
    vk_api_version: str = Field(default="5.199", alias="VK_API_VERSION")

    # --- LLM ---
    llm_provider: str = Field(default="stub", alias="LLM_PROVIDER")
    llm_fallback_provider: str = Field(default="stub", alias="LLM_FALLBACK_PROVIDER")
    llm_api_key: str = Field(default="", alias="LLM_API_KEY")
    llm_base_url: str = Field(default="https://api.openai.com/v1", alias="LLM_BASE_URL")
    llm_model: str = Field(default="gpt-4o", alias="LLM_MODEL")
    llm_timeout: float = Field(default=30.0, alias="LLM_TIMEOUT")
    llm_max_retry: int = Field(default=3, alias="LLM_MAX_RETRY")

    # --- YandexGPT ---
    yandex_api_key: str = Field(default="", alias="YANDEX_API_KEY")
    yandex_folder_id: str = Field(default="", alias="YANDEX_FOLDER_ID")
    yandex_model: str = Field(default="yandexgpt/latest", alias="YANDEX_MODEL")

    # --- Redis ---
    redis_url: str = Field(default="", alias="REDIS_URL")

    # --- Storage ---
    s3_endpoint: str = Field(default="", alias="S3_ENDPOINT")
    s3_bucket: str = Field(default="", alias="S3_BUCKET")
    s3_access_key: str = Field(default="", alias="S3_ACCESS_KEY")
    s3_secret_key: str = Field(default="", alias="S3_SECRET_KEY")
    s3_region: str = Field(default="ru-central1", alias="S3_REGION")
    local_storage_dir: str = Field(default="var/storage", alias="LOCAL_STORAGE_DIR")

    # --- CTA ссылки ---
    professions_map_url: str = Field(
        default="https://rt.ru/map", alias="PROFESSIONS_MAP_URL"
    )
    vacancies_url: str = Field(
        default="https://rt.ru/vacancies", alias="VACANCIES_URL"
    )

    # --- Лимиты ---
    rate_limit_per_minute: int = Field(default=5, alias="RATE_LIMIT_PER_MINUTE")

    # --- Мониторинг ---
    sentry_dsn: str = Field(default="", alias="SENTRY_DSN")
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")

    @property
    def use_redis(self) -> bool:
        return bool(self.redis_url)

    @property
    def use_s3(self) -> bool:
        return bool(self.s3_endpoint and self.s3_bucket)


@lru_cache
def get_settings() -> Settings:
    return Settings()

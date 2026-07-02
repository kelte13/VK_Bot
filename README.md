# VK-бот генерации персональной карточки (Ростелеком)

Асинхронный бэкенд VK-бота: принимает фото + анкету, генерирует текст через LLM,
собирает карточку кодом (Pillow) и возвращает результат в чат с CTA-кнопками.

Реализация по документу `задача/Техническое ТЗ чат-бот Ростелеком.md`.

## Архитектура (3 слоя)

```
VK Callback ─► Ingress (FastAPI) ─► Orchestration (FSM) ─┬─► Generation (LLM)
                                                          └─► Rendering (Pillow+QR)
                                        ↓
                                    VK Sender (карточка + CTA)
```

| Слой | Пакет | Ответственность |
|---|---|---|
| Ingress | `app/ingress` | webhook, confirmation, secret, идемпотентность |
| Orchestration | `app/dialog` | FSM диалога, шаги сценария |
| Generation | `app/generation` | LLM-провайдеры, промпты, валидатор вывода |
| Rendering | `app/rendering` | обработка фото, вёрстка карточки, QR |
| VK | `app/vk` | отправка сообщений, вложения, клавиатуры |
| Storage | `app/storage` | состояние (Redis/memory), файлы (S3/локально) |

## Быстрый старт (локально, без ключей)

Из коробки работает офлайн: `LLM_PROVIDER=stub`, in-memory состояние, файлы в `./var`,
VK в консольном режиме.

```bash
python -m venv .venv && .venv\Scripts\activate      # Windows
pip install -r requirements.txt
cp .env.example .env                                 # при желании поправить

# Проверка всего конвейера (генерация + рендер 4 карточек в var/demo/):
python -m scripts.demo

# Тесты:
pytest

# Запуск webhook-сервиса:
python main.py            # http://localhost:8000  (/health, POST /vk/callback)
```

## Переключение LLM

`.env` → `LLM_PROVIDER`:
- `stub` — оффлайн-шаблон (разработка);
- `openai` — любой OpenAI-совместимый эндпоинт (OpenAI, ProxyAPI/VseGPT/OpenRouter);
- `yandex` — YandexGPT (fallback по бизнес-ТЗ).

`LLM_FALLBACK_PROVIDER` — резерв при сбое основного (ТЗ §8.2).

## Кастомизация без кода

- **Промпты тональностей** — `prompts/{humor,respectful,warm,meme,neutral}.md`.
- **Вёрстка карточек** — `templates/{personal,social}/layout.json` (+ `background.png`, `brand.ttf`).

## Прод

- Redis (`REDIS_URL`), S3/Object Storage (`S3_*`), реальный `VK_TOKEN`/`VK_SECRET`.
- Тяжёлые фичи (детекция лица, удаление фона) — раскомментировать в `requirements.txt`.
- Деплой: `docker build` + Yandex Cloud (см. ТЗ §19).

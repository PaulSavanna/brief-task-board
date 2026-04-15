# Architecture notes

## Design choices

1. **Локальный single-user scope.** Приложение не притворяется multi-user сервисом.
2. **Rule-based board generation.** Генерация задач детерминирована и не зависит от внешних AI API.
3. **Небольшой, но читаемый backend.** HTTP, orchestration, domain state и storage разделены на отдельные слои.

## Request flow

1. FastAPI route валидирует request schema.
2. Service слой создаёт доску или применяет переход статуса.
3. Repository читает или записывает доменные сущности в JSON-файл.
4. API возвращает transport DTO.

## Layer boundaries

### `backend/models`
HTTP request/response модели. Они не используются внутри repository.

### `backend/domain`
Неизменяемые сущности `Board`, `Task`, `ActivityEntry` и enum-ы статусов/приоритетов.

### `backend/services`
Use-case слой. Здесь находится оркестрация генератора, создание доски и optimistic concurrency flow.

### `backend/repositories`
JSON persistence, file locking, storage migration и validation storage payload.

### `frontend/`
Модульный UI без фреймворка: API-вызовы, состояние, рендер и обработка действий пользователя разделены по файлам. Основной пользовательский happy-path покрыт отдельным интеграционным тестом.

## API contract

- `GET /api/boards` возвращает только summary-представление списка досок
- `GET /api/boards/{board_id}` возвращает полную доску, включая tasks и activity
- `PATCH /api/boards/{board_id}/tasks/{task_id}` меняет только статус одной задачи

## Persistence

JSON storage оставлен сознательно:

- приложение запускается без внешней инфраструктуры
- reviewer может быстро проверить состояние в `data/boards.json`
- atomic write и lock покрывают локальный сценарий без лишней сложности

## Non-goals

- multi-user authorization
- shared storage
- distributed locking
- background processing

# Rule-Based Brief Task Board

FastAPI + vanilla JS приложение, которое строит стартовую Kanban-доску из текстового брифа, хранит её в локальном JSON-файле и ведёт историю смены статусов задач. Это supporting fullstack repo: небольшой по scope, но чисто собранный, воспроизводимый и удобный для быстрого ревью.

## Интерфейс

![Скриншот интерфейса](docs/assets/app-screenshot.png)

## Что внутри

- rule-based генератор задач на основе keyword matching и шаблонов из `config/task_library.py`
- FastAPI backend с разделением на API, сервисный слой, доменные сущности и repository
- локальное JSON-хранилище с file lock, atomic write и миграцией старого payload
- узкий `PATCH /api/boards/{board_id}/tasks/{task_id}` для смены статуса одной задачи
- optimistic concurrency через версию доски и machine-readable `409 board_version_conflict`
- vanilla JS frontend без фреймворка: список досок, фильтры, drag-and-drop, клавиатурное перемещение
- pytest, ruff, mypy и отдельная проверка синтаксиса frontend-модулей в CI
- минимальный end-to-end happy-path тест для основного пользовательского сценария

## Честный scope

Что делает проект:

- собирает первичный набор задач из краткого описания проекта
- позволяет хранить несколько досок локально
- поддерживает историю переходов между статусами
- показывает конфликт версий при stale update

Чего в проекте нет:

- LLM, внешних AI API или server-side prompt execution
- multi-user сценариев, auth и shared persistence
- production-инфраструктуры и background jobs

## Стек

- **Backend:** FastAPI, Pydantic v2
- **Frontend:** Vanilla JavaScript modules, HTML, CSS
- **Persistence:** JSON file storage
- **Quality:** Pytest, Ruff, MyPy, GitHub Actions, Node syntax check

## Структура проекта

```text
.
├── app.py
├── backend/
│   ├── api/            # HTTP routes and DI helpers
│   ├── core/           # configuration and shared exceptions
│   ├── domain/         # immutable entities and enums
│   ├── models/         # HTTP request/response schemas
│   ├── repositories/   # JSON storage boundary
│   └── services/       # use-cases and orchestration
├── config/             # rule-based task templates
├── docs/               # short architecture notes
├── frontend/           # modular browser UI
├── tests/
└── .github/workflows/
```

## Запуск локально

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e .[dev]
pytest
uvicorn app:app --host 127.0.0.1 --port 8002 --reload
```

Откройте `http://127.0.0.1:8002`.

## Проверки

```bash
make lint
make frontend-check
make typecheck
make test
make check
```

## API surface

- `POST /api/boards` — создать доску из брифа
- `GET /api/boards` — получить список досок с summary-метаданными
- `GET /api/boards/{board_id}` — получить полную доску с задачами и activity
- `PATCH /api/boards/{board_id}/tasks/{task_id}` — сменить статус одной задачи
- `GET /api/health` — readiness/health check

## Конфигурация

Смотри `.env.example`. Префикс переменных — `TASK_BOARD_`.

## Ограничения

- repository рассчитан на локальный single-user сценарий
- список досок возвращает summary, а не полный payload
- шаблоны задач нужно расширять вручную через `config/task_library.py`

## License

MIT

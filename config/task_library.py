from __future__ import annotations

from dataclasses import dataclass

from backend.domain.enums import TaskPriority, TaskStatus


@dataclass(frozen=True, slots=True)
class TopicTemplate:
    keywords: tuple[str, ...]
    items: tuple[tuple[str, TaskPriority, TaskStatus], ...]


TASK_LIBRARY: tuple[TopicTemplate, ...] = (
    TopicTemplate(
        keywords=("лендинг", "landing", "сайт", "страница", "promo"),
        items=(
            (
                "Определить структуру страницы, оффер и ключевой CTA",
                TaskPriority.high,
                TaskStatus.idea,
            ),
            ("Собрать hero-блок, преимущества и social proof", TaskPriority.high, TaskStatus.build),
            (
                "Подключить форму заявки, защиту от спама и валидацию",
                TaskPriority.high,
                TaskStatus.build,
            ),
            (
                "Проверить мобильную версию, lighthouse и web vitals",
                TaskPriority.medium,
                TaskStatus.review,
            ),
        ),
    ),
    TopicTemplate(
        keywords=("форма", "заявк", "лид", "crm", "webhook"),
        items=(
            ("Спроектировать поля формы и сценарии ошибок", TaskPriority.medium, TaskStatus.idea),
            ("Сохранить лид в CRM или внешний API", TaskPriority.high, TaskStatus.build),
            ("Добавить success, retry и failure-состояния", TaskPriority.medium, TaskStatus.review),
        ),
    ),
    TopicTemplate(
        keywords=("авторизац", "логин", "регистрац", "auth", "oauth", "парол"),
        items=(
            (
                "Определить user journeys для входа, регистрации и восстановления доступа",
                TaskPriority.high,
                TaskStatus.idea,
            ),
            (
                "Реализовать защищённые API-ручки и хранение сессии",
                TaskPriority.high,
                TaskStatus.build,
            ),
            (
                "Проверить права доступа, logout и edge-cases аутентификации",
                TaskPriority.medium,
                TaskStatus.review,
            ),
        ),
    ),
    TopicTemplate(
        keywords=("аналитик", "метрик", "событ", "utm", "ga4", "amplitude"),
        items=(
            ("Согласовать карту продуктовых событий и KPI", TaskPriority.medium, TaskStatus.idea),
            (
                "Внедрить трекинг ключевых действий и campaign tags",
                TaskPriority.medium,
                TaskStatus.build,
            ),
            (
                "Провалидировать события в аналитике и исключить дубли",
                TaskPriority.low,
                TaskStatus.review,
            ),
        ),
    ),
    TopicTemplate(
        keywords=("деплой", "release", "vercel", "railway", "docker", "ci/cd", "deploy"),
        items=(
            (
                "Подготовить конфигурацию окружений, секреты и rollout-план",
                TaskPriority.medium,
                TaskStatus.idea,
            ),
            ("Настроить CI/CD и автоматический деплой", TaskPriority.high, TaskStatus.build),
            ("Прогнать smoke-тесты и post-release checks", TaskPriority.medium, TaskStatus.review),
            (
                "Зафиксировать release checklist и критерии завершения",
                TaskPriority.low,
                TaskStatus.done,
            ),
        ),
    ),
    TopicTemplate(
        keywords=("dashboard", "admin", "панель", "кабинет", "backoffice"),
        items=(
            (
                "Описать роли пользователей, сценарии доступа и навигацию",
                TaskPriority.high,
                TaskStatus.idea,
            ),
            ("Собрать ключевые экраны и таблицы данных", TaskPriority.high, TaskStatus.build),
            (
                "Проверить фильтрацию, сортировку и пустые состояния",
                TaskPriority.medium,
                TaskStatus.review,
            ),
        ),
    ),
)

DEFAULT_TASKS: tuple[tuple[str, TaskPriority, TaskStatus], ...] = (
    ("Уточнить scope, ограничения и критерии приёмки", TaskPriority.high, TaskStatus.idea),
    ("Реализовать основной пользовательский сценарий", TaskPriority.high, TaskStatus.build),
    ("Проверить happy-path, edge-cases и обработку ошибок", TaskPriority.medium, TaskStatus.review),
    ("Задокументировать результат и критерии завершения", TaskPriority.low, TaskStatus.done),
)

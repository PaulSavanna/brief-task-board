from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from typing import Self

from backend.core.exceptions import TaskNotFoundError
from backend.domain.enums import TaskPriority, TaskStatus


@dataclass(frozen=True, slots=True)
class Task:
    task_id: str
    title: str
    priority: TaskPriority
    status: TaskStatus

    def with_status(self, status: TaskStatus) -> Task:
        return replace(self, status=status)


@dataclass(frozen=True, slots=True)
class ActivityEntry:
    event_id: str
    task_id: str
    task_title: str
    from_status: TaskStatus
    to_status: TaskStatus
    changed_at: datetime

    def __post_init__(self) -> None:
        if self.changed_at.tzinfo is None or self.changed_at.utcoffset() is None:
            raise ValueError("changed_at must be timezone-aware.")
        object.__setattr__(self, "changed_at", self.changed_at.astimezone(UTC))


@dataclass(frozen=True, slots=True)
class Board:
    board_id: str
    title: str
    prompt: str
    version: int
    tasks: tuple[Task, ...]
    created_at: datetime
    updated_at: datetime
    activity: tuple[ActivityEntry, ...] = field(default_factory=tuple)

    def __post_init__(self) -> None:
        for field_name in ("created_at", "updated_at"):
            value = getattr(self, field_name)
            if value.tzinfo is None or value.utcoffset() is None:
                raise ValueError(f"{field_name} must be timezone-aware.")
            normalized = value.astimezone(UTC)
            object.__setattr__(self, field_name, normalized)
        if self.updated_at < self.created_at:
            raise ValueError("updated_at must be greater than or equal to created_at.")

    @property
    def sort_key(self) -> tuple[datetime, datetime, str]:
        return (self.updated_at, self.created_at, self.board_id)

    def replace_task_status(self, task_id: str, next_status: TaskStatus, now: datetime) -> Self:
        updated_tasks: list[Task] = []
        task_found = False
        task_changed = False
        changed_task: Task | None = None

        for task in self.tasks:
            if task.task_id == task_id:
                task_found = True
                if task.status == next_status:
                    updated_tasks.append(task)
                    continue
                task_changed = True
                changed_task = task
                updated_tasks.append(task.with_status(next_status))
            else:
                updated_tasks.append(task)

        if not task_found:
            raise TaskNotFoundError(task_id)
        if not task_changed or changed_task is None:
            return self

        activity_entry = ActivityEntry(
            event_id=f"{self.board_id}-{self.version + 1}-{changed_task.task_id}",
            task_id=changed_task.task_id,
            task_title=changed_task.title,
            from_status=changed_task.status,
            to_status=next_status,
            changed_at=now,
        )
        next_activity = (activity_entry, *self.activity)[:25]

        return replace(
            self,
            tasks=tuple(updated_tasks),
            version=self.version + 1,
            updated_at=now,
            activity=next_activity,
        )

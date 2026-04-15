from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from backend.domain.entities import ActivityEntry, Board, Task
from backend.domain.enums import TaskPriority, TaskStatus

TASK_ID_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9_-]{7,63}$"
BOARD_ID_PATTERN = r"^[A-Za-z0-9]{32}$"


class APIModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class GenerateBoardRequest(APIModel):
    prompt: str = Field(min_length=10, max_length=1500)

    @field_validator("prompt")
    @classmethod
    def normalize_prompt(cls, value: str) -> str:
        normalized = " ".join(value.split())
        if len(normalized) < 10:
            raise ValueError("Prompt must contain at least 10 non-whitespace characters.")
        return normalized


class TaskStatusUpdateRequest(APIModel):
    version: int = Field(ge=1)
    status: TaskStatus


class TaskPayload(APIModel):
    id: str = Field(min_length=8, max_length=64, pattern=TASK_ID_PATTERN)
    title: str = Field(min_length=3, max_length=160)
    priority: TaskPriority
    status: TaskStatus

    @field_validator("title")
    @classmethod
    def normalize_title(cls, value: str) -> str:
        normalized = " ".join(value.split()).strip()
        if not normalized:
            raise ValueError("Task title must not be empty.")
        return normalized


class ActivityEntryPayload(APIModel):
    id: str = Field(min_length=8, max_length=128)
    task_id: str = Field(min_length=8, max_length=64, pattern=TASK_ID_PATTERN)
    task_title: str = Field(min_length=3, max_length=160)
    from_status: TaskStatus
    to_status: TaskStatus
    changed_at: datetime

    @field_validator("changed_at")
    @classmethod
    def ensure_utc_timestamp(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("Timestamp must be timezone-aware.")
        return value.astimezone(UTC)

    @classmethod
    def from_entity(cls, item: ActivityEntry) -> ActivityEntryPayload:
        return cls(
            id=item.event_id,
            task_id=item.task_id,
            task_title=item.task_title,
            from_status=item.from_status,
            to_status=item.to_status,
            changed_at=item.changed_at,
        )

    def to_entity(self) -> ActivityEntry:
        return ActivityEntry(
            event_id=self.id,
            task_id=self.task_id,
            task_title=self.task_title,
            from_status=self.from_status,
            to_status=self.to_status,
            changed_at=self.changed_at,
        )


class BoardSummary(APIModel):
    total_tasks: int = Field(ge=0)
    idea: int = Field(ge=0)
    build: int = Field(ge=0)
    review: int = Field(ge=0)
    done: int = Field(ge=0)
    high_priority: int = Field(ge=0)
    completed_ratio: float = Field(ge=0, le=1)
    recent_activity_count: int = Field(ge=0)

    @classmethod
    def from_board(cls, board: Board) -> BoardSummary:
        items = list(board.tasks)
        total_tasks = len(items)
        done_count = sum(1 for task in items if task.status == TaskStatus.done)
        return cls(
            total_tasks=total_tasks,
            idea=sum(1 for task in items if task.status == TaskStatus.idea),
            build=sum(1 for task in items if task.status == TaskStatus.build),
            review=sum(1 for task in items if task.status == TaskStatus.review),
            done=done_count,
            high_priority=sum(1 for task in items if task.priority == TaskPriority.high),
            completed_ratio=0 if total_tasks == 0 else round(done_count / total_tasks, 2),
            recent_activity_count=len(board.activity),
        )

    @classmethod
    def from_payloads(
        cls,
        tasks: list[TaskPayload],
        activity: list[ActivityEntryPayload],
    ) -> BoardSummary:
        total_tasks = len(tasks)
        done_count = sum(1 for task in tasks if task.status == TaskStatus.done)
        return cls(
            total_tasks=total_tasks,
            idea=sum(1 for task in tasks if task.status == TaskStatus.idea),
            build=sum(1 for task in tasks if task.status == TaskStatus.build),
            review=sum(1 for task in tasks if task.status == TaskStatus.review),
            done=done_count,
            high_priority=sum(1 for task in tasks if task.priority == TaskPriority.high),
            completed_ratio=0 if total_tasks == 0 else round(done_count / total_tasks, 2),
            recent_activity_count=len(activity),
        )


class BoardListItemResponse(APIModel):
    id: str = Field(min_length=32, max_length=32, pattern=BOARD_ID_PATTERN)
    title: str = Field(min_length=3, max_length=120)
    version: int = Field(ge=1)
    summary: BoardSummary
    created_at: datetime
    updated_at: datetime

    @field_validator("title")
    @classmethod
    def normalize_title(cls, value: str) -> str:
        normalized = " ".join(value.split()).strip()
        if not normalized:
            raise ValueError("Field must not be empty.")
        return normalized

    @field_validator("created_at", "updated_at")
    @classmethod
    def ensure_utc_aware_timestamp(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("Timestamp must be timezone-aware.")
        return value.astimezone(UTC)

    @model_validator(mode="after")
    def validate_timestamp_order(self) -> Self:
        if self.updated_at < self.created_at:
            raise ValueError("updated_at must be greater than or equal to created_at.")
        return self

    @classmethod
    def from_entity(cls, board: Board) -> BoardListItemResponse:
        return cls(
            id=board.board_id,
            title=board.title,
            version=board.version,
            summary=BoardSummary.from_board(board),
            created_at=board.created_at,
            updated_at=board.updated_at,
        )


class BoardResponse(APIModel):
    id: str = Field(min_length=32, max_length=32, pattern=BOARD_ID_PATTERN)
    title: str = Field(min_length=3, max_length=120)
    prompt: str = Field(min_length=10, max_length=1500)
    version: int = Field(ge=1)
    tasks: list[TaskPayload] = Field(min_length=1, max_length=50)
    summary: BoardSummary | None = None
    activity: list[ActivityEntryPayload] = Field(default_factory=list, max_length=25)
    created_at: datetime
    updated_at: datetime

    @field_validator("title", "prompt")
    @classmethod
    def normalize_text(cls, value: str) -> str:
        normalized = " ".join(value.split()).strip()
        if not normalized:
            raise ValueError("Field must not be empty.")
        return normalized

    @field_validator("created_at", "updated_at")
    @classmethod
    def ensure_utc_aware_timestamp(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("Timestamp must be timezone-aware.")
        return value.astimezone(UTC)

    @model_validator(mode="after")
    def validate_unique_task_ids(self) -> Self:
        task_ids = [task.id for task in self.tasks]
        if len(task_ids) != len(set(task_ids)):
            raise ValueError("Task ids must be unique within a board.")
        if self.updated_at < self.created_at:
            raise ValueError("updated_at must be greater than or equal to created_at.")
        if self.summary is None:
            self.summary = BoardSummary.from_payloads(self.tasks, self.activity)
        return self

    @classmethod
    def from_entity(cls, board: Board) -> BoardResponse:
        return cls(
            id=board.board_id,
            title=board.title,
            prompt=board.prompt,
            version=board.version,
            tasks=[
                TaskPayload(
                    id=task.task_id,
                    title=task.title,
                    priority=task.priority,
                    status=task.status,
                )
                for task in board.tasks
            ],
            summary=BoardSummary.from_board(board),
            activity=[ActivityEntryPayload.from_entity(entry) for entry in board.activity],
            created_at=board.created_at,
            updated_at=board.updated_at,
        )

    def to_entity(self) -> Board:
        return Board(
            board_id=self.id,
            title=self.title,
            prompt=self.prompt,
            version=self.version,
            tasks=tuple(
                Task(
                    task_id=task.id,
                    title=task.title,
                    priority=task.priority,
                    status=task.status,
                )
                for task in self.tasks
            ),
            activity=tuple(item.to_entity() for item in self.activity),
            created_at=self.created_at,
            updated_at=self.updated_at,
        )


class BoardListResponse(APIModel):
    items: list[BoardListItemResponse]


class HealthResponse(APIModel):
    status: Literal["ok", "degraded"]
    storage_ready: bool
    frontend_ready: bool
    version: str


class ValidationIssue(APIModel):
    loc: list[str]
    msg: str
    type: str


class ErrorResponse(APIModel):
    code: str
    detail: str
    errors: list[ValidationIssue] = Field(default_factory=list)


def utc_now() -> datetime:
    return datetime.now(UTC)

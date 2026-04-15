from __future__ import annotations

import contextlib
import json
import os
import sys
import threading
from collections.abc import Iterator, Mapping
from datetime import UTC, datetime
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

from backend.core.exceptions import (
    BoardConflictError,
    BoardNotFoundError,
    IdentifierCollisionError,
    StorageError,
)
from backend.domain.entities import ActivityEntry, Board, Task
from backend.domain.enums import TaskPriority, TaskStatus

TASK_ID_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9_-]{7,63}$"
BOARD_ID_PATTERN = r"^[A-Za-z0-9]{32}$"

if sys.platform == "win32":  # pragma: no cover - not executed in Linux CI.
    import msvcrt
else:  # pragma: no cover - platform-specific import.
    msvcrt = None
    import fcntl


class StorageModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class StoredTask(StorageModel):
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

    @classmethod
    def from_entity(cls, task: Task) -> StoredTask:
        return cls(
            id=task.task_id,
            title=task.title,
            priority=task.priority,
            status=task.status,
        )

    def to_entity(self) -> Task:
        return Task(
            task_id=self.id,
            title=self.title,
            priority=self.priority,
            status=self.status,
        )


class StoredActivityEntry(StorageModel):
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
    def from_entity(cls, item: ActivityEntry) -> StoredActivityEntry:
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


class StoredBoard(StorageModel):
    id: str = Field(min_length=32, max_length=32, pattern=BOARD_ID_PATTERN)
    title: str = Field(min_length=3, max_length=120)
    prompt: str = Field(min_length=10, max_length=1500)
    version: int = Field(ge=1)
    tasks: list[StoredTask] = Field(min_length=1, max_length=50)
    activity: list[StoredActivityEntry] = Field(default_factory=list, max_length=25)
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
    def validate_payload(self) -> StoredBoard:
        task_ids = [task.id for task in self.tasks]
        if len(task_ids) != len(set(task_ids)):
            raise ValueError("Task ids must be unique within a board.")
        if self.updated_at < self.created_at:
            raise ValueError("updated_at must be greater than or equal to created_at.")
        return self

    @classmethod
    def from_entity(cls, board: Board) -> StoredBoard:
        return cls(
            id=board.board_id,
            title=board.title,
            prompt=board.prompt,
            version=board.version,
            tasks=[StoredTask.from_entity(task) for task in board.tasks],
            activity=[StoredActivityEntry.from_entity(item) for item in board.activity],
            created_at=board.created_at,
            updated_at=board.updated_at,
        )

    def to_entity(self) -> Board:
        return Board(
            board_id=self.id,
            title=self.title,
            prompt=self.prompt,
            version=self.version,
            tasks=tuple(task.to_entity() for task in self.tasks),
            activity=tuple(item.to_entity() for item in self.activity),
            created_at=self.created_at,
            updated_at=self.updated_at,
        )


class JSONBoardRepository:
    def __init__(self, file_path: Path) -> None:
        self._file_path = file_path
        self._lock_file_path = file_path.with_suffix(f"{file_path.suffix}.lock")
        self._thread_lock = threading.Lock()
        self._ensure_storage_exists()

    def is_healthy(self) -> bool:
        try:
            with self._storage_lock():
                for board in self._load_boards():
                    _ = board.board_id
        except StorageError:
            return False
        return True

    def list_boards(self) -> list[Board]:
        with self._storage_lock():
            boards = self._load_boards()
        return sorted(boards, key=lambda board: board.sort_key, reverse=True)

    def get_board(self, board_id: str) -> Board:
        with self._storage_lock():
            for board in self._load_boards():
                if board.board_id == board_id:
                    return board
        raise BoardNotFoundError(board_id)

    def create_board(self, board: Board) -> Board:
        with self._storage_lock():
            boards = self._load_boards()
            if any(existing.board_id == board.board_id for existing in boards):
                raise IdentifierCollisionError()
            boards.insert(0, board)
            self._write_boards(boards)
        return board

    def update_board(self, board: Board, expected_version: int) -> Board:
        with self._storage_lock():
            boards = self._load_boards()
            for index, existing_board in enumerate(boards):
                if existing_board.board_id != board.board_id:
                    continue
                if existing_board.version != expected_version:
                    raise BoardConflictError(board.board_id)
                boards[index] = board
                self._write_boards(boards)
                return board
        raise BoardNotFoundError(board.board_id)

    def _ensure_storage_exists(self) -> None:
        try:
            self._file_path.parent.mkdir(parents=True, exist_ok=True)
            self._lock_file_path.parent.mkdir(parents=True, exist_ok=True)
            self._lock_file_path.touch(exist_ok=True)
            if not self._file_path.exists():
                self._write_raw_payload([])
        except OSError as exc:
            raise StorageError("Unable to initialize board storage.") from exc

    @contextlib.contextmanager
    def _storage_lock(self) -> Iterator[None]:
        with self._thread_lock:
            try:
                with self._lock_file_path.open("a+b") as lock_file:
                    if msvcrt is not None:  # pragma: no cover - Windows-only.
                        lock_file.seek(0)
                        msvcrt.locking(lock_file.fileno(), msvcrt.LK_LOCK, 1)
                    else:
                        fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
                    try:
                        yield
                    finally:
                        if msvcrt is not None:  # pragma: no cover - Windows-only.
                            lock_file.seek(0)
                            msvcrt.locking(lock_file.fileno(), msvcrt.LK_UNLCK, 1)
                        else:
                            fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)
            except OSError as exc:
                raise StorageError("Unable to acquire board storage lock.") from exc

    def _load_boards(self) -> list[Board]:
        raw_boards = self._read_raw_payload()
        normalized, has_changes = self._normalize_raw_boards(raw_boards)
        boards = [self._parse_board(item) for item in normalized]
        if has_changes:
            self._write_raw_payload(normalized)
        return boards

    def _read_raw_payload(self) -> list[Any]:
        try:
            content = self._file_path.read_text(encoding="utf-8")
            payload = json.loads(content) if content.strip() else []
        except FileNotFoundError as exc:
            raise StorageError("Board storage file is missing.") from exc
        except json.JSONDecodeError as exc:
            raise StorageError("Board storage contains invalid JSON.") from exc
        except OSError as exc:
            raise StorageError("Board storage is not readable.") from exc

        if not isinstance(payload, list):
            raise StorageError("Board storage must contain a JSON array.")
        return payload

    def _normalize_raw_boards(self, raw_boards: list[Any]) -> tuple[list[dict[str, Any]], bool]:
        normalized_boards: list[dict[str, Any]] = []
        has_changes = False

        for item in raw_boards:
            if not isinstance(item, Mapping):
                raise StorageError("Board storage must contain JSON objects only.")
            normalized_board = dict(item)
            if "version" not in normalized_board:
                normalized_board["version"] = 1
                has_changes = True
            if "activity" not in normalized_board:
                normalized_board["activity"] = []
                has_changes = True
            normalized_boards.append(normalized_board)

        return normalized_boards, has_changes

    def _write_boards(self, boards: list[Board]) -> None:
        payload = [StoredBoard.from_entity(board).model_dump(mode="json") for board in boards]
        self._write_raw_payload(payload)

    def _write_raw_payload(self, payload: list[dict[str, Any]]) -> None:
        temp_path: Path | None = None
        try:
            with NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                delete=False,
                dir=self._file_path.parent,
                suffix=".tmp",
            ) as temp_file:
                json.dump(payload, temp_file, ensure_ascii=False, indent=2)
                temp_file.flush()
                os.fsync(temp_file.fileno())
                temp_path = Path(temp_file.name)

            if temp_path is None:
                raise StorageError("Temporary storage file was not created.")
            temp_path.replace(self._file_path)
        except OSError as exc:
            raise StorageError("Board storage is not writable.") from exc
        finally:
            if temp_path and temp_path.exists():
                temp_path.unlink(missing_ok=True)

    @staticmethod
    def _parse_board(payload: dict[str, Any]) -> Board:
        try:
            return StoredBoard.model_validate(payload).to_entity()
        except (ValidationError, ValueError) as exc:
            raise StorageError("Board storage contains invalid board data.") from exc

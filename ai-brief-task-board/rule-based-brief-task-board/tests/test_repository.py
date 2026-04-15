import json
from pathlib import Path

import pytest

from backend.core.exceptions import StorageError
from backend.repositories.board_repository import JSONBoardRepository


def test_repository_migrates_legacy_boards_without_version_or_activity(tmp_path: Path):
    storage_file = tmp_path / "boards.json"
    storage_file.write_text(
        json.dumps(
            [
                {
                    "id": "a" * 32,
                    "title": "Legacy board",
                    "prompt": "Legacy board prompt with enough length",
                    "tasks": [
                        {
                            "id": "task-0001",
                            "title": "Check migrated version field",
                            "priority": "medium",
                            "status": "idea",
                        }
                    ],
                    "created_at": "2026-04-14T09:00:00+00:00",
                    "updated_at": "2026-04-14T09:00:00+00:00",
                }
            ]
        ),
        encoding="utf-8",
    )

    repository = JSONBoardRepository(storage_file)
    boards = repository.list_boards()

    assert len(boards) == 1
    assert boards[0].version == 1
    assert boards[0].activity == ()

    persisted = json.loads(storage_file.read_text(encoding="utf-8"))
    assert persisted[0]["version"] == 1
    assert persisted[0]["activity"] == []


def test_repository_lists_boards_sorted_by_updated_at_desc(tmp_path: Path):
    storage_file = tmp_path / "boards.json"
    storage_file.write_text(
        json.dumps(
            [
                {
                    "id": "b" * 32,
                    "title": "Older board",
                    "prompt": "Older board prompt with enough length",
                    "version": 1,
                    "activity": [],
                    "tasks": [
                        {
                            "id": "task-0001",
                            "title": "Older task title",
                            "priority": "medium",
                            "status": "idea",
                        }
                    ],
                    "created_at": "2026-04-14T09:00:00+00:00",
                    "updated_at": "2026-04-14T09:00:00+00:00",
                },
                {
                    "id": "c" * 32,
                    "title": "Newer board",
                    "prompt": "Newer board prompt with enough length",
                    "version": 1,
                    "activity": [],
                    "tasks": [
                        {
                            "id": "task-0002",
                            "title": "Newer task title",
                            "priority": "high",
                            "status": "build",
                        }
                    ],
                    "created_at": "2026-04-14T10:00:00+00:00",
                    "updated_at": "2026-04-14T10:00:00+00:00",
                },
            ]
        ),
        encoding="utf-8",
    )

    repository = JSONBoardRepository(storage_file)

    boards = repository.list_boards()

    assert [board.board_id for board in boards] == ["c" * 32, "b" * 32]
    assert repository.is_healthy() is True


def test_repository_rejects_non_object_entries(tmp_path: Path):
    storage_file = tmp_path / "boards.json"
    storage_file.write_text(json.dumps([1]), encoding="utf-8")

    repository = JSONBoardRepository(storage_file)

    with pytest.raises(StorageError, match="JSON objects only"):
        repository.list_boards()


def test_repository_rejects_board_with_updated_at_before_created_at(tmp_path: Path):
    storage_file = tmp_path / "boards.json"
    storage_file.write_text(
        json.dumps(
            [
                {
                    "id": "d" * 32,
                    "title": "Broken board",
                    "prompt": "Broken board prompt with enough length",
                    "version": 1,
                    "activity": [],
                    "tasks": [
                        {
                            "id": "task-0001",
                            "title": "Broken task title",
                            "priority": "medium",
                            "status": "idea",
                        }
                    ],
                    "created_at": "2026-04-14T11:00:00+00:00",
                    "updated_at": "2026-04-14T10:00:00+00:00",
                }
            ]
        ),
        encoding="utf-8",
    )

    repository = JSONBoardRepository(storage_file)

    assert repository.is_healthy() is False

from types import SimpleNamespace

from backend.models.board import GenerateBoardRequest, TaskStatusUpdateRequest
from backend.repositories.board_repository import JSONBoardRepository
from backend.services import board_service
from backend.services.board_generator import RuleBasedBoardGenerator
from backend.services.board_service import BoardService


def test_create_board_retries_when_generated_identifier_collides(tmp_path, monkeypatch):
    storage_file = tmp_path / "boards.json"
    repository = JSONBoardRepository(storage_file)
    generator = RuleBasedBoardGenerator()
    service = BoardService(repository=repository, generator=generator)

    existing_board = service.create_board(
        GenerateBoardRequest(
            prompt="Нужно подготовить initial board для проверки collision handling"
        )
    )

    generated_ids = iter([existing_board.id, "b" * 32])

    def fake_uuid4():
        return SimpleNamespace(hex=next(generated_ids))

    monkeypatch.setattr(board_service, "uuid", SimpleNamespace(uuid4=fake_uuid4))

    created_board = service.create_board(
        GenerateBoardRequest(prompt="Нужно создать ещё одну доску и пережить collision по id")
    )

    assert created_board.id == "b" * 32
    assert len(repository.list_boards()) == 2


def test_update_task_status_changes_only_target_task(tmp_path):
    storage_file = tmp_path / "boards.json"
    repository = JSONBoardRepository(storage_file)
    service = BoardService(repository=repository, generator=RuleBasedBoardGenerator())

    created_board = service.create_board(
        GenerateBoardRequest(prompt="Нужно сделать панель управления с auth и аналитикой")
    )

    updated_board = service.update_task_status(
        created_board.id,
        created_board.tasks[0].id,
        TaskStatusUpdateRequest(version=created_board.version, status="done"),
    )

    assert updated_board.version == created_board.version + 1
    assert updated_board.tasks[0].status == "done"
    assert any(task.status != "done" for task in updated_board.tasks[1:])


def test_update_task_status_is_noop_when_target_status_is_unchanged(tmp_path):
    storage_file = tmp_path / "boards.json"
    repository = JSONBoardRepository(storage_file)
    service = BoardService(repository=repository, generator=RuleBasedBoardGenerator())

    created_board = service.create_board(
        GenerateBoardRequest(prompt="Нужно сделать безопасный no-op update для доски")
    )

    unchanged_board = service.update_task_status(
        created_board.id,
        created_board.tasks[0].id,
        TaskStatusUpdateRequest(
            version=created_board.version,
            status=created_board.tasks[0].status,
        ),
    )

    assert unchanged_board.version == created_board.version
    assert unchanged_board.updated_at == created_board.updated_at

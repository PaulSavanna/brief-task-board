from pathlib import Path

from fastapi.testclient import TestClient

from backend.main import create_app
from backend.repositories.board_repository import JSONBoardRepository
from backend.services.board_generator import RuleBasedBoardGenerator
from backend.services.board_service import BoardService


def build_client(storage_file: Path) -> TestClient:
    repository = JSONBoardRepository(storage_file)
    service = BoardService(repository=repository, generator=RuleBasedBoardGenerator())
    return TestClient(create_app(board_service=service))


def test_main_user_journey_updates_board_summary_and_activity(tmp_path: Path):
    client = build_client(tmp_path / "boards.json")

    index_response = client.get("/")
    assert index_response.status_code == 200
    assert "Rule-Based Brief Task Board" in index_response.text

    create_response = client.post(
        "/api/boards",
        json={"prompt": "Нужно запустить лендинг с аналитикой, формой заявки и деплоем"},
    )
    assert create_response.status_code == 201
    created_board = create_response.json()

    list_before_update = client.get("/api/boards")
    assert list_before_update.status_code == 200
    summary_before_update = list_before_update.json()["items"][0]["summary"]
    assert summary_before_update["recent_activity_count"] == 0

    first_task = created_board["tasks"][0]
    patch_response = client.patch(
        f"/api/boards/{created_board['id']}/tasks/{first_task['id']}",
        json={"version": created_board["version"], "status": "done"},
    )
    assert patch_response.status_code == 200

    detail_response = client.get(f"/api/boards/{created_board['id']}")
    assert detail_response.status_code == 200
    board_after_update = detail_response.json()

    assert board_after_update["version"] == created_board["version"] + 1
    assert any(
        task["id"] == first_task["id"] and task["status"] == "done"
        for task in board_after_update["tasks"]
    )
    assert len(board_after_update["activity"]) == 1

    list_after_update = client.get("/api/boards")
    assert list_after_update.status_code == 200
    summary_after_update = list_after_update.json()["items"][0]["summary"]
    assert summary_after_update["recent_activity_count"] == 1
    assert summary_after_update["done"] >= created_board["summary"]["done"] + 1

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.main import create_app
from backend.repositories.board_repository import JSONBoardRepository
from backend.services.board_generator import RuleBasedBoardGenerator
from backend.services.board_service import BoardService


def build_client(storage_file: Path) -> TestClient:
    repository = JSONBoardRepository(storage_file)
    service = BoardService(repository=repository, generator=RuleBasedBoardGenerator())
    return TestClient(create_app(board_service=service))


@pytest.fixture()
def client(tmp_path: Path) -> TestClient:
    return build_client(tmp_path / "boards.json")


def test_create_and_list_board_flow(client: TestClient):
    create_response = client.post(
        "/api/boards",
        json={"prompt": "Нужно запустить лендинг с формой заявки, аналитикой и деплоем на Vercel"},
    )

    assert create_response.status_code == 201
    location = create_response.headers["location"]
    assert location.endswith(f"/api/boards/{create_response.json()['id']}")

    payload = create_response.json()
    assert payload["title"].startswith("Нужно запустить лендинг")
    assert len(payload["tasks"]) >= 4
    assert payload["version"] == 1
    assert len(payload["id"]) == 32
    assert payload["summary"]["recent_activity_count"] == 0

    list_response = client.get("/api/boards")
    assert list_response.status_code == 200
    listed_payload = list_response.json()
    assert len(listed_payload["items"]) == 1
    assert listed_payload["items"][0]["id"] == payload["id"]
    assert listed_payload["items"][0]["summary"]["total_tasks"] == len(payload["tasks"])
    assert "tasks" not in listed_payload["items"][0]
    assert "prompt" not in listed_payload["items"][0]
    assert "activity" not in listed_payload["items"][0]


def test_get_board_returns_single_board(client: TestClient):
    created = client.post(
        "/api/boards",
        json={"prompt": "Нужно сделать страницу с формой и базовой аналитикой"},
    ).json()

    response = client.get(f"/api/boards/{created['id']}")

    assert response.status_code == 200
    payload = response.json()
    assert payload["id"] == created["id"]
    assert payload["title"] == created["title"]


def test_patch_task_status_increments_version_and_appends_activity(client: TestClient):
    created = client.post(
        "/api/boards",
        json={"prompt": "Нужно сделать admin панель с авторизацией"},
    ).json()

    task = created["tasks"][0]
    response = client.patch(
        f"/api/boards/{created['id']}/tasks/{task['id']}",
        json={"version": created["version"], "status": "done"},
    )

    assert response.status_code == 200
    updated = response.json()
    assert updated["version"] == created["version"] + 1
    assert next(item for item in updated["tasks"] if item["id"] == task["id"])["status"] == "done"
    assert updated["summary"]["recent_activity_count"] == 1
    assert updated["activity"][0]["task_id"] == task["id"]
    assert updated["activity"][0]["from_status"] == task["status"]
    assert updated["activity"][0]["to_status"] == "done"


def test_patch_task_status_is_noop_when_status_is_unchanged(client: TestClient):
    created = client.post(
        "/api/boards",
        json={"prompt": "Нужно спроектировать onboarding flow для нового продукта"},
    ).json()
    task = created["tasks"][0]

    response = client.patch(
        f"/api/boards/{created['id']}/tasks/{task['id']}",
        json={"version": created["version"], "status": task["status"]},
    )

    assert response.status_code == 200
    updated = response.json()
    assert updated["version"] == created["version"]
    assert updated["updated_at"] == created["updated_at"]
    assert updated["activity"] == []


def test_stale_update_returns_machine_readable_409(client: TestClient):
    created = client.post(
        "/api/boards",
        json={"prompt": "Нужно собрать onboarding flow для нового SaaS продукта"},
    ).json()
    task = created["tasks"][0]

    first_update = client.patch(
        f"/api/boards/{created['id']}/tasks/{task['id']}",
        json={"version": created["version"], "status": "build"},
    )
    assert first_update.status_code == 200

    stale_update = client.patch(
        f"/api/boards/{created['id']}/tasks/{task['id']}",
        json={"version": created["version"], "status": "done"},
    )

    assert stale_update.status_code == 409
    assert stale_update.json()["code"] == "board_version_conflict"


def test_request_models_forbid_unexpected_fields(client: TestClient):
    response = client.post(
        "/api/boards",
        json={
            "prompt": "Нужно подготовить качественный launch plan для продукта",
            "ignored": True,
        },
    )

    assert response.status_code == 422
    payload = response.json()
    assert payload["code"] == "validation_error"
    assert any(issue["type"] == "extra_forbidden" for issue in payload["errors"])


def test_invalid_payload_returns_structured_422(client: TestClient):
    response = client.post("/api/boards", json={"prompt": "small"})

    assert response.status_code == 422
    payload = response.json()
    assert payload["code"] == "validation_error"
    assert "at least 10" in payload["detail"]
    assert payload["errors"]


def test_security_headers_and_cache_control_are_present(client: TestClient):
    response = client.get("/")
    asset_response = client.get("/assets/styles.css")

    assert response.status_code == 200
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert "default-src 'self'" in response.headers["content-security-policy"]
    assert "object-src 'none'" in response.headers["content-security-policy"]
    assert response.headers["cache-control"] == "no-store"
    assert asset_response.headers["cache-control"] == "public, max-age=3600, must-revalidate"


def test_oversized_payload_returns_413(client: TestClient):
    response = client.post(
        "/api/boards",
        headers={"Content-Length": str(20_000)},
        content=b"{}",
    )

    assert response.status_code == 413
    assert response.json()["code"] == "payload_too_large"


def test_invalid_content_length_header_returns_400(client: TestClient):
    response = client.post(
        "/api/boards",
        headers={"Content-Length": "invalid"},
        content=b"{}",
    )

    assert response.status_code == 400
    assert response.json()["code"] == "invalid_content_length"


def test_healthcheck_reports_storage_status(client: TestClient):
    response = client.get("/api/health")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["storage_ready"] is True
    assert payload["frontend_ready"] is True
    assert payload["version"] == "2.3.0"


def test_healthcheck_returns_503_for_invalid_storage(tmp_path: Path):
    storage_file = tmp_path / "boards.json"
    storage_file.write_text("{not-valid-json", encoding="utf-8")
    client = build_client(storage_file)

    response = client.get("/api/health")

    assert response.status_code == 503
    payload = response.json()
    assert payload["status"] == "degraded"
    assert payload["storage_ready"] is False
    assert payload["frontend_ready"] is True

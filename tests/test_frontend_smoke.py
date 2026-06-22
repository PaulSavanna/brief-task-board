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


def test_frontend_index_references_local_assets(tmp_path: Path):
    client = build_client(tmp_path / "boards.json")

    response = client.get("/")

    assert response.status_code == 200
    body = response.text
    assert 'src="/assets/main.js"' in body
    assert 'href="/assets/styles.css"' in body
    assert "Rule-Based Brief Task Board" in body


def test_frontend_assets_are_served(tmp_path: Path):
    client = build_client(tmp_path / "boards.json")

    script_response = client.get("/assets/main.js")
    styles_response = client.get("/assets/styles.css")

    assert script_response.status_code == 200
    assert "loadBoardById" in script_response.text
    assert styles_response.status_code == 200
    assert ".app-shell" in styles_response.text

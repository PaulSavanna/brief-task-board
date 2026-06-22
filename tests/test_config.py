import pytest

from backend.core.config import Settings


@pytest.fixture(autouse=True)
def clear_env(monkeypatch):
    keys = [
        "TASK_BOARD_MAX_REQUEST_SIZE_BYTES",
        "TASK_BOARD_PORT",
        "TASK_BOARD_DOCS_ENABLED",
    ]
    for key in keys:
        monkeypatch.delenv(key, raising=False)


def test_settings_from_env_rejects_invalid_integer(monkeypatch):
    monkeypatch.setenv("TASK_BOARD_PORT", "invalid")

    with pytest.raises(ValueError, match="TASK_BOARD_PORT must be an integer"):
        Settings.from_env()


def test_settings_from_env_rejects_invalid_boolean(monkeypatch):
    monkeypatch.setenv("TASK_BOARD_DOCS_ENABLED", "maybe")

    with pytest.raises(ValueError, match="Invalid boolean value"):
        Settings.from_env()

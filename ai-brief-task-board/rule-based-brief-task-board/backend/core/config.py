from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

ENV_PREFIX = "TASK_BOARD_"


def _env(name: str, default: str | Path) -> str | Path:
    return os.getenv(f"{ENV_PREFIX}{name}", default)


def _field_name(name: str) -> str:
    return f"{ENV_PREFIX}{name}"


def _parse_bool(value: str | None, default: bool) -> bool:
    if value is None:
        return default
    normalized = value.strip().lower()
    if normalized in {"1", "true", "yes", "on"}:
        return True
    if normalized in {"0", "false", "no", "off"}:
        return False
    raise ValueError(f"Invalid boolean value: {value!r}")


def _parse_int(value: str | None, *, default: int, minimum: int, field_name: str) -> int:
    raw_value = str(default) if value is None else value.strip()
    try:
        parsed = int(raw_value)
    except ValueError as exc:
        raise ValueError(f"{field_name} must be an integer.") from exc
    if parsed < minimum:
        raise ValueError(f"{field_name} must be greater than or equal to {minimum}.")
    return parsed


@dataclass(frozen=True, slots=True)
class Settings:
    project_name: str
    api_prefix: str
    app_version: str
    docs_enabled: bool
    max_request_size_bytes: int
    frontend_entrypoint: str
    base_dir: Path
    data_dir: Path
    frontend_dir: Path
    boards_file: Path
    host: str
    port: int

    @classmethod
    def from_env(cls) -> Settings:
        base_dir = Path(_env("BASE_DIR", Path(__file__).resolve().parents[2])).resolve()
        data_dir = Path(_env("DATA_DIR", base_dir / "data")).resolve()
        frontend_dir = Path(_env("FRONTEND_DIR", base_dir / "frontend")).resolve()
        boards_file = Path(_env("STORAGE_FILE", data_dir / "boards.json")).resolve()

        return cls(
            project_name=str(_env("PROJECT_NAME", "Rule-Based Brief Task Board")),
            api_prefix=str(_env("API_PREFIX", "/api")),
            app_version=str(_env("APP_VERSION", "2.3.0")),
            docs_enabled=_parse_bool(str(_env("DOCS_ENABLED", "true")), True),
            max_request_size_bytes=_parse_int(
                str(_env("MAX_REQUEST_SIZE_BYTES", "16384")),
                default=16384,
                minimum=1024,
                field_name=_field_name("MAX_REQUEST_SIZE_BYTES"),
            ),
            frontend_entrypoint=str(_env("FRONTEND_ENTRYPOINT", "index.html")),
            base_dir=base_dir,
            data_dir=data_dir,
            frontend_dir=frontend_dir,
            boards_file=boards_file,
            host=str(_env("HOST", "127.0.0.1")),
            port=_parse_int(
                str(_env("PORT", "8002")),
                default=8002,
                minimum=1,
                field_name=_field_name("PORT"),
            ),
        )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings.from_env()

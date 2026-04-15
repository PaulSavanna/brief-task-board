from __future__ import annotations

from typing import cast

from fastapi import Request

from backend.core.config import Settings
from backend.services.board_service import BoardService


def get_board_service(request: Request) -> BoardService:
    return cast(BoardService, request.app.state.board_service)


def get_settings(request: Request) -> Settings:
    return cast(Settings, request.app.state.settings)

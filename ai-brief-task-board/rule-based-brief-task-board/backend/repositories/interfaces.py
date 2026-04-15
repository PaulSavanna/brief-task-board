from __future__ import annotations

from typing import Protocol

from backend.domain.entities import Board


class BoardRepository(Protocol):
    def is_healthy(self) -> bool: ...

    def list_boards(self) -> list[Board]: ...

    def get_board(self, board_id: str) -> Board: ...

    def create_board(self, board: Board) -> Board: ...

    def update_board(self, board: Board, expected_version: int) -> Board: ...

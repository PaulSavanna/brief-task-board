from __future__ import annotations

import uuid

from backend.core.exceptions import IdentifierCollisionError, StorageError
from backend.domain.entities import Board
from backend.models.board import (
    BoardListItemResponse,
    BoardResponse,
    GenerateBoardRequest,
    TaskStatusUpdateRequest,
    utc_now,
)
from backend.repositories.interfaces import BoardRepository
from backend.services.board_generator import RuleBasedBoardGenerator

MAX_BOARD_ID_ATTEMPTS = 5


class BoardService:
    def __init__(self, repository: BoardRepository, generator: RuleBasedBoardGenerator) -> None:
        self._repository = repository
        self._generator = generator

    def is_storage_healthy(self) -> bool:
        return self._repository.is_healthy()

    def list_boards(self) -> list[BoardListItemResponse]:
        return [
            BoardListItemResponse.from_entity(board) for board in self._repository.list_boards()
        ]

    def get_board(self, board_id: str) -> BoardResponse:
        return BoardResponse.from_entity(self._repository.get_board(board_id))

    def create_board(self, payload: GenerateBoardRequest) -> BoardResponse:
        for _ in range(MAX_BOARD_ID_ATTEMPTS):
            timestamp = utc_now()
            board = Board(
                board_id=uuid.uuid4().hex,
                title=self._generator.generate_title(payload.prompt),
                prompt=payload.prompt,
                version=1,
                tasks=self._generator.generate_tasks(payload.prompt),
                created_at=timestamp,
                updated_at=timestamp,
            )
            try:
                return BoardResponse.from_entity(self._repository.create_board(board))
            except IdentifierCollisionError:
                continue
        raise StorageError("Unable to generate a unique board identifier.")

    def update_task_status(
        self,
        board_id: str,
        task_id: str,
        payload: TaskStatusUpdateRequest,
    ) -> BoardResponse:
        existing_board = self._repository.get_board(board_id)
        updated_board = existing_board.replace_task_status(
            task_id=task_id,
            next_status=payload.status,
            now=utc_now(),
        )
        if updated_board.version == existing_board.version:
            return BoardResponse.from_entity(existing_board)
        return BoardResponse.from_entity(
            self._repository.update_board(updated_board, expected_version=payload.version)
        )

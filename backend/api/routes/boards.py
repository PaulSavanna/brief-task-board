from typing import Annotated

from fastapi import APIRouter, Depends, Path, Request, Response, status

from backend.api.dependencies import get_board_service
from backend.models.board import (
    BoardListResponse,
    BoardResponse,
    GenerateBoardRequest,
    TaskStatusUpdateRequest,
)
from backend.services.board_service import BoardService

BoardServiceDependency = Annotated[BoardService, Depends(get_board_service)]
BoardIdPath = Annotated[
    str,
    Path(min_length=32, max_length=32, pattern=r"^[A-Za-z0-9]{32}$"),
]
TaskIdPath = Annotated[
    str,
    Path(min_length=8, max_length=64, pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{7,63}$"),
]

router = APIRouter(prefix="/boards", tags=["boards"])


@router.get("", response_model=BoardListResponse)
def list_boards(service: BoardServiceDependency) -> BoardListResponse:
    return BoardListResponse(items=service.list_boards())


@router.get("/{board_id}", response_model=BoardResponse)
def get_board(board_id: BoardIdPath, service: BoardServiceDependency) -> BoardResponse:
    return service.get_board(board_id)


@router.post("", response_model=BoardResponse, status_code=status.HTTP_201_CREATED)
def create_board(
    payload: GenerateBoardRequest,
    request: Request,
    response: Response,
    service: BoardServiceDependency,
) -> BoardResponse:
    board = service.create_board(payload)
    response.headers["Location"] = str(request.url_for("get_board", board_id=board.id))
    return board


@router.patch("/{board_id}/tasks/{task_id}", response_model=BoardResponse)
def update_task_status(
    board_id: BoardIdPath,
    task_id: TaskIdPath,
    payload: TaskStatusUpdateRequest,
    service: BoardServiceDependency,
) -> BoardResponse:
    return service.update_task_status(board_id, task_id, payload)

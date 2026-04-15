from __future__ import annotations


class AppError(Exception):
    def __init__(self, *, code: str, detail: str, status_code: int) -> None:
        self.code = code
        self.detail = detail
        self.status_code = status_code
        super().__init__(detail)


class StorageError(AppError):
    def __init__(self, detail: str = "Board storage is unavailable.") -> None:
        super().__init__(code="storage_unavailable", detail=detail, status_code=500)


class IdentifierCollisionError(AppError):
    def __init__(self, detail: str = "Generated identifier already exists.") -> None:
        super().__init__(code="identifier_collision", detail=detail, status_code=409)


class BoardNotFoundError(AppError):
    def __init__(self, board_id: str) -> None:
        super().__init__(
            code="board_not_found",
            detail=f"Board '{board_id}' was not found.",
            status_code=404,
        )


class TaskNotFoundError(AppError):
    def __init__(self, task_id: str) -> None:
        super().__init__(
            code="task_not_found",
            detail=f"Task '{task_id}' was not found in the selected board.",
            status_code=404,
        )


class BoardConflictError(AppError):
    def __init__(self, board_id: str) -> None:
        super().__init__(
            code="board_version_conflict",
            detail=f"Board '{board_id}' has changed on the server. Refresh and try again.",
            status_code=409,
        )

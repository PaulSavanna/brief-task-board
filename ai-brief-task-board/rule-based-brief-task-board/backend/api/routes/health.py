from typing import Annotated

from fastapi import APIRouter, Depends, Response, status

from backend.api.dependencies import get_board_service, get_settings
from backend.core.config import Settings
from backend.models.board import HealthResponse
from backend.services.board_service import BoardService

router = APIRouter(prefix="/health", tags=["health"])

BoardServiceDependency = Annotated[BoardService, Depends(get_board_service)]
SettingsDependency = Annotated[Settings, Depends(get_settings)]


@router.get("", response_model=HealthResponse)
def healthcheck(
    response: Response,
    service: BoardServiceDependency,
    settings: SettingsDependency,
) -> HealthResponse:
    storage_ready = service.is_storage_healthy()
    frontend_ready = settings.frontend_dir.joinpath(settings.frontend_entrypoint).exists()
    is_ready = storage_ready and frontend_ready
    response.status_code = status.HTTP_200_OK if is_ready else status.HTTP_503_SERVICE_UNAVAILABLE
    return HealthResponse(
        status="ok" if is_ready else "degraded",
        storage_ready=storage_ready,
        frontend_ready=frontend_ready,
        version=settings.app_version,
    )

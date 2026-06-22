from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable

import uvicorn
from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from backend.api.routes import boards, health
from backend.core.config import Settings, get_settings
from backend.core.exceptions import AppError
from backend.models.board import ErrorResponse, ValidationIssue
from backend.repositories.board_repository import JSONBoardRepository
from backend.services.board_generator import RuleBasedBoardGenerator
from backend.services.board_service import BoardService

logger = logging.getLogger(__name__)

API_CACHE_CONTROL = "no-store"
ASSET_CACHE_CONTROL = "public, max-age=3600, must-revalidate"
CONTENT_SECURITY_POLICY = (
    "default-src 'self'; "
    "script-src 'self'; "
    "style-src 'self'; "
    "img-src 'self' data:; "
    "font-src 'self'; "
    "connect-src 'self'; "
    "object-src 'none'; "
    "base-uri 'self'; "
    "form-action 'self'; "
    "frame-ancestors 'none'"
)

SECURITY_HEADERS = {
    "Referrer-Policy": "same-origin",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Content-Security-Policy": CONTENT_SECURITY_POLICY,
}


class MaxBodySizeMiddleware:
    def __init__(self, app: ASGIApp, max_bytes: int) -> None:
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["method"] not in {"POST", "PUT", "PATCH"}:
            await self.app(scope, receive, send)
            return

        headers = {
            key.decode("latin-1"): value.decode("latin-1")
            for key, value in scope.get("headers", [])
        }
        content_length = headers.get("content-length")
        if content_length is not None:
            try:
                if int(content_length) > self.max_bytes:
                    await _send_json_response(
                        scope,
                        receive,
                        send,
                        status.HTTP_413_CONTENT_TOO_LARGE,
                        ErrorResponse(
                            code="payload_too_large", detail="Request payload is too large."
                        ),
                    )
                    return
            except ValueError:
                await _send_json_response(
                    scope,
                    receive,
                    send,
                    status.HTTP_400_BAD_REQUEST,
                    ErrorResponse(
                        code="invalid_content_length", detail="Invalid Content-Length header."
                    ),
                )
                return

        bytes_received = 0

        async def receive_with_limit() -> Message:
            nonlocal bytes_received
            message = await receive()
            if message.get("type") == "http.request":
                body = message.get("body", b"")
                if isinstance(body, bytes):
                    bytes_received += len(body)
                if bytes_received > self.max_bytes:
                    raise PayloadTooLargeError
            return message

        try:
            await self.app(scope, receive_with_limit, send)
        except PayloadTooLargeError:
            await _send_json_response(
                scope,
                receive,
                send,
                status.HTTP_413_CONTENT_TOO_LARGE,
                ErrorResponse(code="payload_too_large", detail="Request payload is too large."),
            )


class PayloadTooLargeError(Exception):
    pass


async def _send_json_response(
    scope: Scope,
    receive: Receive,
    send: Send,
    status_code: int,
    payload: ErrorResponse,
) -> None:
    response = JSONResponse(status_code=status_code, content=payload.model_dump())
    await response(scope, receive, send)


def build_board_service(settings: Settings) -> BoardService:
    repository = JSONBoardRepository(settings.boards_file)
    generator = RuleBasedBoardGenerator()
    return BoardService(repository=repository, generator=generator)


def create_app(
    *, settings: Settings | None = None, board_service: BoardService | None = None
) -> FastAPI:
    resolved_settings = settings or get_settings()
    application = FastAPI(
        title=resolved_settings.project_name,
        version=resolved_settings.app_version,
        docs_url="/docs" if resolved_settings.docs_enabled else None,
        redoc_url="/redoc" if resolved_settings.docs_enabled else None,
    )

    application.state.settings = resolved_settings
    application.state.board_service = board_service or build_board_service(resolved_settings)
    application.add_middleware(
        MaxBodySizeMiddleware, max_bytes=resolved_settings.max_request_size_bytes
    )

    application.mount(
        "/assets",
        StaticFiles(directory=resolved_settings.frontend_dir, check_dir=False),
        name="frontend-assets",
    )

    @application.middleware("http")
    async def add_response_headers(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        response = await call_next(request)
        for header_name, header_value in SECURITY_HEADERS.items():
            response.headers.setdefault(header_name, header_value)
        if request.url.path.startswith("/assets/"):
            response.headers.setdefault("Cache-Control", ASSET_CACHE_CONTROL)
        else:
            response.headers.setdefault("Cache-Control", API_CACHE_CONTROL)
        return response

    application.include_router(health.router, prefix=resolved_settings.api_prefix)
    application.include_router(boards.router, prefix=resolved_settings.api_prefix)

    @application.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(resolved_settings.frontend_dir / resolved_settings.frontend_entrypoint)

    @application.exception_handler(AppError)
    async def handle_app_error(_: Request, exc: AppError) -> JSONResponse:
        if exc.status_code >= 500:
            logger.exception("Application error: %s", exc.detail)
        return JSONResponse(
            status_code=exc.status_code,
            content=ErrorResponse(code=exc.code, detail=exc.detail).model_dump(),
        )

    @application.exception_handler(RequestValidationError)
    async def handle_validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        issues = [
            ValidationIssue(
                loc=[str(part) for part in error.get("loc", [])],
                msg=error.get("msg", "Invalid request payload."),
                type=error.get("type", "validation_error"),
            )
            for error in exc.errors()
        ]
        detail = issues[0].msg if issues else "Invalid request payload."
        return JSONResponse(
            status_code=422,
            content=ErrorResponse(
                code="validation_error", detail=detail, errors=issues
            ).model_dump(),
        )

    @application.exception_handler(Exception)
    async def handle_unexpected_error(_: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled error", exc_info=exc)
        return JSONResponse(
            status_code=500,
            content=ErrorResponse(
                code="internal_server_error", detail="Unexpected server error."
            ).model_dump(),
        )

    return application


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(name)s | %(message)s")
    runtime_settings = get_settings()
    uvicorn.run("app:app", host=runtime_settings.host, port=runtime_settings.port, reload=False)

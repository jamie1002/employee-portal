"""≒ Node 版 middleware/errorHandler.js。統一錯誤回應形狀：{"error": {"message", "code"}}。"""
import asyncpg
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from starlette.responses import Response

from app.utils.app_error import AppError
from app.utils.json_response import CustomJSONResponse
from app.utils.logger import logger

# PostgreSQL 錯誤轉譯對照（見 Node 版 errorHandler.js 的 PG_ERROR_STATUS/PG_ERROR_MESSAGE）。
_PG_EXCEPTION_MAP = {
    asyncpg.UniqueViolationError: (409, "資料已存在，違反唯一性限制。", "23505"),
    asyncpg.ExclusionViolationError: (409, "此操作與既有資料衝突。", "23P01"),
    asyncpg.ForeignKeyViolationError: (400, "關聯的資料不存在或不合法。", "23503"),
}


def _error_body(message: str, code: str | None = None) -> dict:
    body = {"message": message}
    if code is not None:
        body["code"] = code
    return {"error": body}


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _handle_app_error(request: Request, exc: AppError) -> Response:
        return CustomJSONResponse(status_code=exc.status_code, content=_error_body(exc.message, exc.code))

    @app.exception_handler(RequestValidationError)
    async def _handle_validation_error(request: Request, exc: RequestValidationError) -> Response:
        errors = exc.errors()
        message = errors[0]["msg"] if errors else "請求格式不正確"
        if message.startswith("Value error, "):
            message = message[len("Value error, "):]
        return CustomJSONResponse(status_code=400, content=_error_body(message, "VALIDATION_ERROR"))

    for exc_class, (status_code, message, code) in _PG_EXCEPTION_MAP.items():

        def _make_handler(status_code=status_code, message=message, code=code):
            async def _handler(request: Request, exc: Exception) -> Response:
                logger.warning(f"PostgreSQL 錯誤碼 {code} 已轉譯為 {status_code}", err=str(exc))
                return CustomJSONResponse(status_code=status_code, content=_error_body(message, code))

            return _handler

        app.add_exception_handler(exc_class, _make_handler())

    @app.exception_handler(Exception)
    async def _handle_unexpected_error(request: Request, exc: Exception) -> Response:
        logger.error("未預期的伺服器錯誤", err=str(exc))
        return CustomJSONResponse(status_code=500, content=_error_body("伺服器發生未預期的錯誤，請稍後再試。"))

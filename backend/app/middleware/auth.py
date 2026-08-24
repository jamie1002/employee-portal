"""≒ Node 版 middleware/authenticate.js + authorize.js（FastAPI Depends 版本）。"""
from fastapi import Depends, Header

from app.repositories import user as user_repository
from app.utils.app_error import AppError
from app.utils.jwt_utils import verify_token

UNAUTHORIZED_MESSAGE = "請先登入"


async def get_current_user(authorization: str | None = Header(default=None)) -> dict:
    if not authorization or not authorization.startswith("Bearer "):
        raise AppError(401, UNAUTHORIZED_MESSAGE, "UNAUTHORIZED")

    token = authorization[len("Bearer "):]

    try:
        payload = verify_token(token)
    except Exception:
        raise AppError(401, "登入已逾期或憑證無效，請重新登入", "INVALID_TOKEN") from None

    user = await user_repository.find_by_id(payload["id"])
    if not user:
        raise AppError(401, UNAUTHORIZED_MESSAGE, "UNAUTHORIZED")

    return {"id": user["id"], "role": user["role"], "department_id": user["department_id"]}


def require_roles(*roles: str):
    """限制端點僅特定角色可存取（≒ Node 版 authorize()）。"""

    async def dependency(current_user: dict = Depends(get_current_user)) -> dict:
        if current_user["role"] not in roles:
            raise AppError(403, "權限不足，無法執行此操作", "FORBIDDEN")
        return current_user

    return dependency

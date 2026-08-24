"""≒ Node 版 routes/user.routes.js + controllers/user.controller.js。

員工資訊是全公司通訊錄用途：GET /users 任何已登入角色皆可查，異動操作僅限 admin。
"""
from fastapi import APIRouter, Body, Depends, Request

from app.middleware.auth import get_current_user, require_roles
from app.schemas.user import parse_create_user, parse_update_user, parse_user_query
from app.services import user as user_service
from app.utils.app_error import AppError

router = APIRouter()


def _parse_id(user_id: str) -> int:
    try:
        return int(user_id)
    except ValueError:
        raise AppError(404, "找不到該使用者", "NOT_FOUND") from None


@router.get("/users", status_code=200)
async def list_users(request: Request, current_user: dict = Depends(get_current_user)):
    parsed = parse_user_query(dict(request.query_params))
    users = await user_service.list_users(parsed["department_id"])
    return {"users": users}


@router.post("/users", status_code=201)
async def create(payload: dict = Body(default={}), current_user: dict = Depends(require_roles("admin"))):
    data = parse_create_user(payload)
    user = await user_service.create_user(data["name"], data["email"], data["role"], data["department_id"], data["password"])
    return {"user": user}


@router.put("/users/{user_id}", status_code=200)
async def update(
    user_id: str, payload: dict = Body(default={}), current_user: dict = Depends(require_roles("admin"))
):
    data = parse_update_user(payload)
    user = await user_service.update_user(
        _parse_id(user_id),
        data["name"],
        data["email"],
        data["role"],
        data["department_id"],
        data["extension_number"],
        data["hire_date"],
    )
    return {"user": user}


@router.delete("/users/{user_id}", status_code=200)
async def remove(user_id: str, current_user: dict = Depends(require_roles("admin"))):
    await user_service.delete_user(_parse_id(user_id), current_user["id"])
    return {"message": "帳號已刪除"}

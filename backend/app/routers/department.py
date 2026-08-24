"""≒ Node 版 routes/department.routes.js + controllers/department.controller.js。"""
from fastapi import APIRouter, Body, Depends

from app.middleware.auth import require_roles
from app.schemas.user import parse_create_department, parse_update_department
from app.services import department as department_service
from app.utils.app_error import AppError

router = APIRouter()


def _parse_id(department_id: str) -> int:
    try:
        return int(department_id)
    except ValueError:
        raise AppError(404, "找不到該部門", "NOT_FOUND") from None


@router.get("/departments", status_code=200)
async def list_departments(current_user: dict = Depends(require_roles("admin", "manager"))):
    departments = await department_service.list_departments()
    return {"departments": departments}


@router.post("/departments", status_code=201)
async def create(payload: dict = Body(default={}), current_user: dict = Depends(require_roles("admin"))):
    data = parse_create_department(payload)
    department = await department_service.create_department(data["name"], data["manager_id"])
    return {"department": department}


@router.put("/departments/{department_id}", status_code=200)
async def update(
    department_id: str, payload: dict = Body(default={}), current_user: dict = Depends(require_roles("admin"))
):
    data = parse_update_department(payload)
    department = await department_service.update_department(_parse_id(department_id), data["name"], data["manager_id"])
    return {"department": department}


@router.delete("/departments/{department_id}", status_code=200)
async def remove(department_id: str, current_user: dict = Depends(require_roles("admin"))):
    await department_service.delete_department(_parse_id(department_id))
    return {"message": "部門已刪除"}

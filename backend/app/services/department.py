"""≒ Node 版 services/department.service.js。"""
from app.repositories import department as department_repository
from app.repositories import user as user_repository
from app.utils.app_error import AppError


async def list_departments() -> list[dict]:
    return await department_repository.find_all()


async def _assert_valid_manager(manager_id: int | None) -> None:
    if manager_id is None:
        return
    candidate = await user_repository.find_by_id(manager_id)
    if not candidate or candidate["role"] not in ("manager", "admin"):
        raise AppError(400, "部門主管必須具備 manager 或 admin 角色", "INVALID_MANAGER_ROLE")


async def create_department(name: str, manager_id: int | None) -> dict:
    await _assert_valid_manager(manager_id)
    return await department_repository.create(name, manager_id)


async def update_department(department_id: int, name: str, manager_id: int | None) -> dict:
    await _assert_valid_manager(manager_id)
    updated = await department_repository.update(department_id, name, manager_id)
    if not updated:
        raise AppError(404, "找不到該部門", "NOT_FOUND")
    return updated


async def delete_department(department_id: int) -> None:
    deleted = await department_repository.delete_by_id(department_id)
    if not deleted:
        raise AppError(404, "找不到該部門", "NOT_FOUND")

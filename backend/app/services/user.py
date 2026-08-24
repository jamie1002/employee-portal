"""≒ Node 版 services/user.service.js。"""
import asyncio

import asyncpg

from app.repositories import department as department_repository
from app.repositories import user as user_repository
from app.services.mailer import build_account_created_mail, send_mail
from app.utils.app_error import AppError
from app.utils.clock import get_virtual_now
from app.utils.datetime_utils import to_taipei
from app.utils.password import hash_password

EMAIL_CONFLICT_MESSAGE = "此電子郵件已被使用"


async def _assert_department_exists(department_id: int | None) -> None:
    if department_id is None:
        return
    department = await department_repository.find_by_id(department_id)
    if not department:
        raise AppError(400, "指定的部門不存在", "DEPARTMENT_NOT_FOUND")


async def list_users(department_id: int | None = None) -> list[dict]:
    """「員工資訊」是全公司通訊錄用途，任何已登入角色皆可查全公司清單。"""
    return await user_repository.find_all(department_id)


async def _assert_single_admin_slot(new_role: str, current_user_id: int | None) -> None:
    """唯一管理者：系統同時只能存在一位 admin。current_user_id 為 None 代表新增使用者情境。"""
    if new_role != "admin":
        return

    admin_count = await user_repository.count_by_role("admin")
    if admin_count == 0:
        return

    if current_user_id is not None:
        existing = await user_repository.find_public_by_id(current_user_id)
        if existing and existing["role"] == "admin":
            return  # 本來就是 admin，不算新增

    raise AppError(400, "系統僅允許一位管理者，已存在管理者帳號", "SINGLE_ADMIN_ONLY")


async def create_user(name: str, email: str, role: str, department_id: int | None, password: str) -> dict:
    """先寫入資料庫並提交，再發信；發信不等待、不影響此函式的行為。"""
    await _assert_department_exists(department_id)
    await _assert_single_admin_slot(role, None)

    password_hash = await hash_password(password)
    # employee_no 的年份跟著展示虛擬時鐘走（見批次三 #19/#22），而非伺服器的真實年份，
    # 否則展示時鐘撥到別的年份時，當場新增的員工編號年份會跟畫面上的「現在」對不起來。
    employee_no_year = to_taipei(await get_virtual_now()).year
    try:
        user = await user_repository.create(name, email, password_hash, role, department_id, employee_no_year)
    except asyncpg.UniqueViolationError:
        raise AppError(409, EMAIL_CONFLICT_MESSAGE, "EMAIL_ALREADY_EXISTS") from None

    mail = build_account_created_mail(user["name"], user["email"])
    asyncio.create_task(send_mail(**mail))

    return user


async def _assert_not_last_admin(user_id: int, new_role: str) -> None:
    """若目標使用者目前是 admin、且變更後不再是 admin，須確認系統還有其他 admin。"""
    if new_role == "admin":
        return

    existing = await user_repository.find_public_by_id(user_id)
    if not existing or existing["role"] != "admin":
        return

    admin_count = await user_repository.count_by_role("admin")
    if admin_count <= 1:
        raise AppError(400, "系統至少須保留一位系統管理者，無法變更最後一位管理者的角色", "LAST_ADMIN_PROTECTED")


async def update_user(
    user_id: int,
    name: str,
    email: str,
    role: str,
    department_id: int | None,
    extension_number: str | None,
    hire_date: str | None,
) -> dict:
    await _assert_department_exists(department_id)
    await _assert_not_last_admin(user_id, role)
    await _assert_single_admin_slot(role, user_id)

    try:
        updated = await user_repository.update(
            user_id, name, email, role, department_id, extension_number, hire_date
        )
    except asyncpg.UniqueViolationError:
        raise AppError(409, EMAIL_CONFLICT_MESSAGE, "EMAIL_ALREADY_EXISTS") from None

    if not updated:
        raise AppError(404, "找不到該使用者", "NOT_FOUND")
    return updated


async def delete_user(user_id: int, actor_id: int) -> None:
    if user_id == actor_id:
        raise AppError(400, "不得刪除自己的帳號", "CANNOT_DELETE_SELF")

    deleted = await user_repository.delete_by_id(user_id)
    if not deleted:
        raise AppError(404, "找不到該使用者", "NOT_FOUND")

"""批次三 #18：出勤異動顯示——權限範圍比照 §4.7／§4.1 的既有規則：
本人一律可查自己；admin 全公司；manager 限同部門。
"""
from app.repositories import attendance as attendance_repository
from app.repositories import user as user_repository
from app.utils.app_error import AppError


async def get_changes(current_user: dict, user_id: int | None, department_id: int | None, start_date: str, end_date: str) -> list[dict]:
    role = current_user["role"]

    if role == "employee":
        # 查詢對象一律取自 token，故意不理會 user_id／department_id 參數。
        user_ids = [current_user["id"]]
    elif role == "manager":
        if user_id is not None:
            target = await user_repository.find_public_by_id(user_id)
            if not target or target["department_id"] != current_user["department_id"]:
                raise AppError(403, "僅能查詢所屬部門成員的出勤異動", "FORBIDDEN")
            user_ids = [user_id]
        else:
            scope_department_id = department_id if department_id is not None else current_user["department_id"]
            if scope_department_id != current_user["department_id"]:
                raise AppError(403, "僅能查詢所屬部門成員的出勤異動", "FORBIDDEN")
            members = await user_repository.find_all(department_id=scope_department_id)
            user_ids = [m["id"] for m in members]
    else:  # admin
        if user_id is not None:
            user_ids = [user_id]
        else:
            members = await user_repository.find_all(department_id=department_id)
            user_ids = [m["id"] for m in members]

    if not user_ids:
        return []

    return await attendance_repository.find_changes(user_ids, start_date, end_date)

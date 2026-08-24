"""≒ Node 版 services/auth.service.js。"""
from app.repositories import user as user_repository
from app.utils.app_error import AppError
from app.utils.jwt_utils import sign_token
from app.utils.password import compare_password, hash_password

# 帳號不存在與密碼錯誤回傳完全相同的訊息與狀態碼，避免使用者列舉。
INVALID_CREDENTIALS_MESSAGE = "電子郵件或密碼錯誤"

# 三組展示帳號的帳密須永遠與 README 公告的值一致，任何訪客都能直接登入。
# 僅在前端擋掉還不夠，故在服務層一併鎖死，不論呼叫來源。
DEMO_ACCOUNT_EMAILS = {"admin@demo.com", "manager@demo.com", "employee@demo.com"}


def _to_public_user(user: dict) -> dict:
    return {
        "id": user["id"],
        "name": user["name"],
        "email": user["email"],
        "role": user["role"],
        "department_id": user["department_id"],
        "is_first_login": user["is_first_login"],
    }


async def login(email: str, password: str) -> dict:
    user = await user_repository.find_by_email(email)
    if not user:
        raise AppError(401, INVALID_CREDENTIALS_MESSAGE, "INVALID_CREDENTIALS")

    is_match = await compare_password(password, user["password_hash"])
    if not is_match:
        raise AppError(401, INVALID_CREDENTIALS_MESSAGE, "INVALID_CREDENTIALS")

    token = sign_token({"id": user["id"], "role": user["role"], "department_id": user["department_id"]})

    return {"token": token, "user": _to_public_user(user)}


async def get_current_user(user_id: int) -> dict:
    user = await user_repository.find_by_id(user_id)
    if not user:
        raise AppError(401, "使用者不存在", "USER_NOT_FOUND")
    return _to_public_user(user)


async def change_password(user_id: int, old_password: str, new_password: str) -> dict:
    user = await user_repository.find_by_id(user_id)
    if not user:
        raise AppError(401, "使用者不存在", "USER_NOT_FOUND")

    if user["email"].lower() in DEMO_ACCOUNT_EMAILS:
        raise AppError(403, "展示帳號密碼固定不可變更，請建立新員工帳號體驗此功能", "DEMO_ACCOUNT_PASSWORD_LOCKED")

    is_match = await compare_password(old_password, user["password_hash"])
    if not is_match:
        raise AppError(401, "舊密碼不正確", "INVALID_OLD_PASSWORD")

    is_same_as_old = await compare_password(new_password, user["password_hash"])
    if is_same_as_old:
        raise AppError(400, "新密碼不得與目前密碼相同", "PASSWORD_UNCHANGED")

    new_hash = await hash_password(new_password)
    updated = await user_repository.update_password(user_id, new_hash)
    if not updated or updated["id"] != user_id:
        raise AppError(500, "密碼更新失敗，請稍後再試", "PASSWORD_UPDATE_FAILED")

    return await get_current_user(user_id)

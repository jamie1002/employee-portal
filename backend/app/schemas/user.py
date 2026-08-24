"""≒ Node 版 validators/user.schema.js。"""
import re

from app.schemas.common import parse_optional_date_str, require_str, validation_error

ROLES = ["admin", "manager", "employee"]
ROLE_MESSAGE = "角色必須為 admin、manager 或 employee"
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _parse_email(data: dict) -> str:
    email = require_str(data, "email", "請填寫電子郵件").strip()
    if not _EMAIL_RE.match(email):
        raise validation_error("電子郵件格式不正確")
    return email


def _parse_nullable_positive_int(data: dict, field: str, message: str) -> int | None:
    if field not in data or data[field] is None:
        return None
    try:
        value = int(data[field])
    except (TypeError, ValueError):
        raise validation_error(message) from None
    if value <= 0:
        raise validation_error(message)
    return value


def parse_create_user(data: dict) -> dict:
    name = require_str(data, "name", "請填寫姓名").strip()
    email = _parse_email(data)
    role = data.get("role")
    if role not in ROLES:
        raise validation_error(ROLE_MESSAGE)
    department_id = _parse_nullable_positive_int(data, "department_id", "department_id 格式不正確")
    password = data.get("password")
    if not isinstance(password, str) or len(password) < 8:
        raise validation_error("初始密碼至少須 8 碼")
    return {"name": name, "email": email, "role": role, "department_id": department_id, "password": password}


def parse_update_user(data: dict) -> dict:
    name = require_str(data, "name", "請填寫姓名").strip()
    email = _parse_email(data)
    role = data.get("role")
    if role not in ROLES:
        raise validation_error(ROLE_MESSAGE)
    department_id = _parse_nullable_positive_int(data, "department_id", "department_id 格式不正確")

    extension_number = data.get("extension_number")
    if extension_number is not None:
        if not isinstance(extension_number, str):
            raise validation_error("分機號碼過長")
        extension_number = extension_number.strip()
        if len(extension_number) > 20:
            raise validation_error("分機號碼過長")

    hire_date = parse_optional_date_str(data, "hire_date", "到職日格式須為 YYYY-MM-DD")

    return {
        "name": name,
        "email": email,
        "role": role,
        "department_id": department_id,
        "extension_number": extension_number,
        "hire_date": hire_date,
    }


def parse_user_query(params: dict) -> dict:
    department_id = _parse_nullable_positive_int(params, "department_id", "department_id 格式不正確")
    return {"department_id": department_id}


def parse_create_department(data: dict) -> dict:
    name = require_str(data, "name", "請填寫部門名稱").strip()
    manager_id = _parse_nullable_positive_int(data, "manager_id", "manager_id 格式不正確")
    return {"name": name, "manager_id": manager_id}


parse_update_department = parse_create_department
